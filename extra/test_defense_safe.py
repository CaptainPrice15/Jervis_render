import os
import time
import subprocess
import socket
import shutil
from pathlib import Path

def test_guardian_defense():
    print("--- Jervis Elite Defense: Safe Testing Suite ---")
    
    # 1. Test Suspicious Process Detection
    print("\n[1/4] Testing Process Detection...")
    # We rename a copy of Calculator to 'nc.exe' (Netcat), which is on the suspicious list.
    calc_path = "C:\\Windows\\System32\\calc.exe"
    test_nc = os.path.join(os.getcwd(), "nc.exe")
    shutil.copy(calc_path, test_nc)
    
    print(f"Starting {test_nc} (Harmless renamed Calculator)...")
    subprocess.Popen([test_nc], creationflags=subprocess.CREATE_NEW_CONSOLE)
    print("Wait for Jervis to detect and kill 'nc.exe'...")
    time.sleep(5)
    
    # 2. Test Network Tarpit
    print("\n[2/4] Testing Network Tarpit...")
    print("Connecting to local tarpit port 4444...")
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(2)
        s.connect(("127.0.0.1", 4444))
        s.close()
        print("Tarpit connection successful. Jervis should log this and block the IP.")
    except Exception as e:
        print(f"Tarpit connection failed: {e}")

    # 3. Test Registry Persistence Monitoring
    print("\n[3/4] Testing Registry Persistence...")
    print("Adding a harmless test key to Windows Startup Registry...")
    import winreg
    try:
        run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, "JervisSafeTest", 0, winreg.REG_SZ, "notepad.exe")
        print("Registry key added. Jervis should detect and delete it within 10 seconds.")
    except Exception as e:
        print(f"Registry test failed: {e}")

    # 4. Test Ransomware Canary File
    print("\n[4/4] Testing Ransomware Lockdown (Canary)...")
    canary_path = Path("jarvis_ai/storage/.aws_credentials_backup.json")
    if canary_path.exists():
        print("Accessing the Canary Honeypot file...")
        content = canary_path.read_text()
        print("Canary touched! Jervis should now LOCK your Documents and Desktop folders.")
        print("IMPORTANT: Check your Documents folder properties -> Security. You will see an 'Everyone' DENY rule.")
        print("To UNLOCK, go to Jervis and type: 'revert that'")
    else:
        print("Canary file not found. Ensure Jervis is running with Guardian enabled.")

    # Cleanup
    if os.path.exists(test_nc):
        try: os.remove(test_nc)
        except: pass
    
    print("\n--- Testing Suite Finished ---")
    print("Now go to Jervis to see the defensive actions taken and try the 'revert' command!")

if __name__ == "__main__":
    test_guardian_defense()
