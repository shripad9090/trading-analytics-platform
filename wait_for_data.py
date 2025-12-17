"""
Automatic data wait script - checks every 10 seconds
"""
import requests
import time
import sys

def check_ohlc():
    try:
        r = requests.get("http://localhost:5000/api/prices/BTCUSDT?timeframe=1m&limit=5", timeout=2)
        data = r.json()
        return len(data.get('data', [])) > 0
    except:
        return False

def check_ticks():
    try:
        r = requests.get("http://localhost:5000/api/ticks/BTCUSDT?limit=1", timeout=2)
        data = r.json()
        return len(data.get('data', [])) > 0
    except:
        return False

print("\n" + "="*70)
print("⏰ WAITING FOR OHLC BARS TO BE CREATED...")
print("="*70)
print("\n💡 This process:")
print("   1. WebSocket receives ticks (✅ Already working!)")
print("   2. Resampler creates OHLC bars every 60 seconds")
print("   3. After 2-3 bars, frontend will show charts")
print("\n🔄 Checking every 10 seconds... (Press Ctrl+C to stop)")
print("="*70 + "\n")

attempt = 0
max_wait = 180  # 3 minutes

while attempt < max_wait:
    attempt += 10
    
    # Check ticks first
    has_ticks = check_ticks()
    has_ohlc = check_ohlc()
    
    elapsed = attempt
    print(f"⏱️  [{elapsed}s] Ticks: {'✅' if has_ticks else '❌'} | OHLC: {'✅' if has_ohlc else '⏳'}", end='')
    
    if has_ohlc:
        print(" <- 🎉 READY!")
        break
    else:
        print(f" (waiting...)")
    
    time.sleep(10)

if has_ohlc:
    print("\n" + "="*70)
    print("🎉 SUCCESS! OHLC DATA IS NOW AVAILABLE!")
    print("="*70)
    print("\n✅ Your frontend should now work!")
    print("\n📋 Next steps:")
    print("   1. Go to your frontend: http://localhost:8501")
    print("   2. Click the '🔄 Refresh Now' button")
    print("   3. Charts should appear!")
    print("\n   OR refresh the browser page (F5 or Ctrl+R)")
    print("="*70 + "\n")
else:
    print("\n" + "="*70)
    print("⚠️  Still waiting after 3 minutes")
    print("="*70)
    print("\n🔍 Check backend terminal for:")
    print("   - 'Resampled X bars for BTCUSDT @ 1m'")
    print("\n   If you don't see this, restart the backend:")
    print("   1. Press Ctrl+C in backend terminal")
    print("   2. Run: python app.py")
    print("="*70 + "\n")