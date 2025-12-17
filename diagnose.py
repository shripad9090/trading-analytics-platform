"""
Quick diagnostic to check data collection status
"""
import requests
import time

def check_data():
    print("\n" + "="*60)
    print("🔍 QUICK DATA CHECK")
    print("="*60)
    
    # Check ticks
    print("\n1️⃣ Checking TICK data...")
    try:
        r = requests.get("http://localhost:5000/api/ticks/BTCUSDT?limit=5", timeout=2)
        data = r.json()
        
        if data.get('data') and len(data['data']) > 0:
            print(f"   ✅ FOUND {len(data['data'])} ticks!")
            print(f"   Latest tick: {data['data'][0]['symbol']} @ ${data['data'][0]['price']}")
            ticks_ok = True
        else:
            print(f"   ❌ NO TICKS YET")
            print(f"   Message: {data.get('message', 'Unknown')}")
            ticks_ok = False
    except Exception as e:
        print(f"   ❌ ERROR: {e}")
        ticks_ok = False
    
    # Check OHLC
    print("\n2️⃣ Checking OHLC data (1-minute bars)...")
    try:
        r = requests.get("http://localhost:5000/api/prices/BTCUSDT?timeframe=1m&limit=5", timeout=2)
        data = r.json()
        
        if data.get('data') and len(data['data']) > 0:
            print(f"   ✅ FOUND {len(data['data'])} OHLC bars!")
            latest = data['data'][-1]
            print(f"   Latest bar: O={latest['open']:.2f} C={latest['close']:.2f}")
            ohlc_ok = True
        else:
            print(f"   ❌ NO OHLC BARS YET")
            print(f"   Message: {data.get('message', 'Unknown')}")
            ohlc_ok = False
    except Exception as e:
        print(f"   ❌ ERROR: {e}")
        ohlc_ok = False
    
    # Summary
    print("\n" + "="*60)
    print("📊 DIAGNOSIS")
    print("="*60)
    
    if not ticks_ok:
        print("❌ PROBLEM: WebSocket not receiving data")
        print("\n🔧 SOLUTIONS:")
        print("   1. Check backend terminal for WebSocket errors")
        print("   2. Make sure you replaced backend/websocket_client.py")
        print("   3. Restart backend: Ctrl+C then 'python app.py'")
        print("\n📝 Look for this in backend logs:")
        print("   ✅ 'WebSocket connection established'")
        print("   ❌ 'HTTP 404' or 'Max reconnection attempts'")
        
    elif not ohlc_ok:
        print("⏳ WAITING: Ticks coming in, OHLC bars not ready")
        print("\n💡 This is NORMAL on first run!")
        print("   - Ticks arrive immediately")
        print("   - OHLC bars are created every 60 seconds")
        print("   - First 1m bar appears after ~90 seconds")
        print("\n⏰ WAIT 2 minutes, then run this again:")
        print("   python diagnose.py")
        
    else:
        print("🎉 SUCCESS! Data collection working!")
        print("\n✅ Next steps:")
        print("   1. Refresh your frontend page")
        print("   2. Or click 'Refresh Now' button")
        print("   3. Charts should now appear!")
    
    print("="*60 + "\n")

if __name__ == "__main__":
    check_data()