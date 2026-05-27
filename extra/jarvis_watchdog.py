import sys
import time
import subprocess
import os

try:
    import psutil
except ImportError:
    print("psutil not available, watchdog cannot run.")
    sys.exit(1)

def main():
    if len(sys.argv) < 2:
        print("Usage: python jarvis_watchdog.py <PID_TO_MONITOR>")
        sys.exit(1)

    target_pid = int(sys.argv[1])
    memory_limit_mb = 550 # Slightly higher than internal limit to allow for spikes
    
    print(f"Jervis Watchdog started. Monitoring PID: {target_pid} (Limit: {memory_limit_mb}MB)")
    
    try:
        proc = psutil.Process(target_pid)
    except psutil.NoSuchProcess:
        print("Target process does not exist.")
        sys.exit(1)

    while True:
        try:
            # Check if the process is still running
            if not proc.is_running():
                print("Jervis process terminated. Restarting...")
                restart_jervis()
                break
                
            # Check memory usage
            rss_mb = proc.memory_info().rss / (1024 * 1024)
            if rss_mb > memory_limit_mb:
                print(f"Jervis exceeded memory limit ({rss_mb:.1f}MB > {memory_limit_mb}MB). Restarting for optimization...")
                # Kill the process and restart
                proc.kill()
                restart_jervis()
                break

            time.sleep(5) # Poll every 5 seconds
        except psutil.NoSuchProcess:
            print("Jervis process terminated (NoSuchProcess). Restarting...")
            restart_jervis()
            break
        except Exception as e:
            time.sleep(2)

def restart_jervis():
    startup_cmd = [sys.executable, "-m", "jarvis_ai.main"]
    if os.name == 'nt':
        subprocess.Popen(startup_cmd, creationflags=subprocess.CREATE_NEW_CONSOLE)
    else:
        subprocess.Popen(startup_cmd)

if __name__ == "__main__":
    main()
