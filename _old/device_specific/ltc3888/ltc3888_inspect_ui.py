"""
LTPowerPlay UI Inspector
Launches LTPowerPlay and prints out the UI structure to understand how to automate it
"""
import time
from pywinauto import Application, Desktop


def inspect_ltpowerplay():
    """Launch LTPowerPlay and inspect its UI structure"""
    LTPOWERPLAY_PATH = r"C:\Program Files (x86)\Analog Devices\LTpowerPlay\LTpowerPlay.Shell.exe"
    
    print("="*60)
    print("LAUNCHING LTPOWERPLAY FOR UI INSPECTION")
    print("="*60)
    print(f"Path: {LTPOWERPLAY_PATH}")
    print("\nLaunching application...")
    
    try:
        # Launch
        app = Application(backend="uia").start(LTPOWERPLAY_PATH, timeout=15)
        print("✓ Application started")
        
        # Wait for window
        time.sleep(3)
        
        # Find windows
        print("\n" + "="*60)
        print("SEARCHING FOR WINDOWS...")
        print("="*60)
        
        desktop = Desktop(backend="uia")
        windows = desktop.windows()
        
        print(f"\nFound {len(windows)} windows")
        
        # Look for LTPowerPlay-related windows
        ltpower_keywords = ['ltpower', 'pmbus', 'analog devices', 'already running']
        ltpower_windows = []
        
        print("\nAll windows found:")
        for i, w in enumerate(windows[:20]):  # First 20
            try:
                title = w.window_text()
                print(f"  {i}: '{title}'")
                if any(keyword in title.lower() for keyword in ltpower_keywords):
                    ltpower_windows.append(w)
            except:
                pass
        
        if not ltpower_windows:
            print("\nNo LTPowerPlay-related windows found")
            return
        
        print(f"\nFound {len(ltpower_windows)} LTPowerPlay window(s)")
        
        for idx, window in enumerate(ltpower_windows):
            print(f"\n{'='*60}")
            print(f"WINDOW {idx}: {window.window_text()}")
            print("="*60)
            
            # Print control structure
            try:
                window.print_control_identifiers(depth=2)
            except Exception as e:
                print(f"Error printing controls: {e}")
        
        print("\n" + "="*60)
        print("UI INSPECTION COMPLETE")
        print("="*60)
        print("\nKeeping window open for 10 seconds for manual inspection...")
        time.sleep(10)
        
        # Close
        print("\nClosing application...")
        for w in ltpower_windows:
            try:
                w.close()
            except:
                pass
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    inspect_ltpowerplay()
