#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""install.py 的关键回归：替换 asar 必须先确认文件不再被占用。

背景（2026-12-03 22:56 实测日志）：
    22:56:25  [1/5] 关闭客户端
    22:56:26  [3/5] 生成补丁并同步 exe 哈希
    22:56:26  [!!] 安装失败：WinError 5 拒绝访问
                'app.asar.new' -> 'app.asar'

从"关闭"到"替换"只隔 1 秒。原实现 kill() 用 tasklist 轮询，
**任务列表里进程消失 ≠ 文件句柄已释放**（Windows 上退出与释放有时序间隙），
一旦 tasklist 暂时查不到就 return，紧接着 os.replace 就撞上 WinError 5。

这里验证修复后的行为契约：
1. 正常替换一次成功，且不引入无谓延迟
2. 目标被占用时重试，占用解除后成功
3. 重试耗尽后给出含可操作指引的错误，不是裸 WinError 5

用法：python tools/test_install_replace.py
"""
import importlib.util
import os
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def load_install():
    p = os.path.join(HERE, "install.py")
    spec = importlib.util.spec_from_file_location("_inst", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    fails = []

    def check(name, ok, detail=""):
        print("  %s %-46s %s" % ("[ok]" if ok else "[x]", name, detail))
        if not ok:
            fails.append(name)

    try:
        m = load_install()
    except Exception as e:
        print("[x] 加载 install.py 失败：%s" % e)
        print("\nFAIL 1")
        return 1

    if not hasattr(m, "replace_with_retry"):
        print("[x] install.py 里找不到 replace_with_retry（修复尚未落地）")
        print("\nFAIL 1")
        return 1

    tmpdir = tempfile.mkdtemp(prefix="wb-replace-")

    def fresh(dst_content=b"OLD"):
        src = os.path.join(tmpdir, "src.bin")
        dst = os.path.join(tmpdir, "dst.bin")
        with open(src, "wb") as f:
            f.write(b"NEW")
        with open(dst, "wb") as f:
            f.write(dst_content)
        return src, dst

    # 1) 正常替换：一次成功且不拖延
    src, dst = fresh()
    t0 = time.time()
    ok = m.replace_with_retry(src, dst, retries=5, delay=0.05)
    dt = time.time() - t0
    check("正常替换成功", bool(ok) and open(dst, "rb").read() == b"NEW", "耗时 %.2fs" % dt)
    check("正常替换不拖延（<0.2s）", dt < 0.2, "%.3fs" % dt)

    # 2) 目标被占用 → 重试中等到释放后成功
    src, dst = fresh()
    fh = open(dst, "rb")          # 占住句柄（Windows 上阻止 replace）
    released = {"at": None}
    t0 = time.time()

    def _release():
        time.sleep(0.15)
        try:
            fh.close()
        except Exception:
            pass
        released["at"] = time.time() - t0

    th = threading.Thread(target=_release)
    th.start()
    ok2 = m.replace_with_retry(src, dst, retries=20, delay=0.05)
    th.join()
    check("被占用时重试成功", bool(ok2) and open(dst, "rb").read() == b"NEW",
          "释放于 %.2fs" % (released["at"] or -1))

    # 3) 重试耗尽 → 抛带指引的错误
    #    不能用真实文件系统制造「一直占用」：POSIX 允许替换已打开文件，
    #    Linux CI 上造不出来；用目录又会抛 IsADirectoryError（不可重试，行为正确）。
    #    所以这里直接 monkeypatch os.replace，让它始终抛「被占用」类错误，
    #    这才是对「重试耗尽分支」的精确验证，且完全跨平台。
    import errno as _errno

    real_replace = os.replace

    def _always_busy(a, b):
        raise OSError(_errno.EACCES, "拒绝访问", b)

    os.replace = _always_busy
    try:
        src, dst = fresh()
        err = None
        try:
            m.replace_with_retry(src, dst, retries=3, delay=0.01)
        except Exception as e:
            err = e
    finally:
        os.replace = real_replace
    msg = str(err or "")
    check("重试耗尽时抛异常", err is not None, type(err).__name__ if err else "未抛出")
    check("错误信息含可操作指引",
          ("关闭" in msg) or ("占用" in msg) or ("client" in msg.lower()), msg[:70])

    # 4) 不可重试的错误要立即抛，不能白等 10 秒
    import time as _t
    t0 = _t.time()
    os.replace = lambda a, b: (_ for _ in ()).throw(OSError(2, "No such file"))
    try:
        try:
            m.replace_with_retry(src, dst, retries=40, delay=0.25)
            raised = False
        except OSError:
            raised = True
    finally:
        os.replace = real_replace
    dt = _t.time() - t0
    check("不可重试错误立即抛（<0.2s）", raised and dt < 0.2, "%.2fs" % dt)

    print("-" * 60)
    if fails:
        print("FAIL %d：%s" % (len(fails), " | ".join(fails)))
        return 1
    print("PASS 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())