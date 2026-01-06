import subprocess
import time
import signal
import sys

# 运行main.py
proc = subprocess.Popen([sys.executable, 'src/main.py'], 
                       stdout=subprocess.PIPE, 
                       stderr=subprocess.STDOUT,
                       text=True,
                       bufsize=1,
                       universal_newlines=True)

# 等待5秒
try:
    for i in range(5):
        line = proc.stdout.readline()
        if line:
            print(line.strip())
        time.sleep(1)
except KeyboardInterrupt:
    pass
finally:
    # 终止进程
    proc.terminate()
    proc.wait(timeout=2)
    if proc.poll() is None:
        proc.kill()
    
    # 读取剩余输出
    remaining = proc.stdout.read()
    if remaining:
        print(remaining)