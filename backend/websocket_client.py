"""
WebSocket client for connecting to Binance real-time data feed
FIXED: Corrected WebSocket URL format
"""
import asyncio
import json
import websockets
from datetime import datetime
from typing import Callable, List, Optional
from loguru import logger
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import config


class BinanceWebSocketClient:
    """
    Manages WebSocket connection to Binance and streams tick data
    """
    
    def __init__(self, symbols: List[str], callback: Callable):
        """
        Initialize WebSocket client
        
        Args:
            symbols: List of trading symbols (e.g., ['btcusdt', 'ethusdt'])
            callback: Async function to handle incoming tick data
        """
        self.symbols = [s.lower() for s in symbols]
        self.callback = callback
        self.ws_url = self._build_stream_url()
        self.websocket = None
        self.is_running = False
        self.reconnect_attempts = 0
        
    def _build_stream_url(self) -> str:
        """
        Build WebSocket URL for multiple symbols
        
        CORRECT FORMAT: wss://stream.binance.com:9443/ws/btcusdt@trade
        For multiple streams: wss://stream.binance.com:9443/stream?streams=btcusdt@trade/ethusdt@trade
        """
        if len(self.symbols) == 1:
            # Single stream
            return f"wss://stream.binance.com:9443/ws/{self.symbols[0]}@trade"
        else:
            # Multiple streams
            streams = "/".join([f"{symbol}@trade" for symbol in self.symbols])
            return f"wss://stream.binance.com:9443/stream?streams={streams}"
    
    async def connect(self):
        """Establish WebSocket connection"""
        try:
            logger.info(f"Connecting to Binance WebSocket: {self.ws_url}")
            self.websocket = await websockets.connect(
                self.ws_url,
                ping_interval=20,
                ping_timeout=config.WEBSOCKET_TIMEOUT
            )
            self.is_running = True
            self.reconnect_attempts = 0
            logger.success("WebSocket connection established")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to WebSocket: {e}")
            return False
    
    async def disconnect(self):
        """Close WebSocket connection"""
        self.is_running = False
        if self.websocket:
            await self.websocket.close()
            logger.info("WebSocket connection closed")
    
    async def _reconnect(self):
        """Handle reconnection logic"""
        if self.reconnect_attempts >= config.MAX_RECONNECT_ATTEMPTS:
            logger.error("Max reconnection attempts reached. Giving up.")
            return False
        
        self.reconnect_attempts += 1
        wait_time = config.RECONNECT_DELAY * self.reconnect_attempts
        logger.warning(f"Reconnecting in {wait_time} seconds (attempt {self.reconnect_attempts})...")
        await asyncio.sleep(wait_time)
        
        return await self.connect()
    
    def _parse_tick_data(self, raw_data: dict) -> dict:
        """
        Parse raw WebSocket message into standardized tick format
        
        For single stream, data comes directly.
        For multi-stream, data is wrapped: {"stream": "...", "data": {...}}
        
        Returns:
            dict: {
                'timestamp': datetime,
                'symbol': str,
                'price': float,
                'quantity': float,
                'trade_id': int,
                'is_buyer_maker': bool
            }
        """
        # Handle multi-stream format
        if 'stream' in raw_data and 'data' in raw_data:
            data = raw_data['data']
        else:
            data = raw_data
        
        return {
            'timestamp': datetime.fromtimestamp(data['T'] / 1000),
            'symbol': data['s'].upper(),
            'price': float(data['p']),
            'quantity': float(data['q']),
            'trade_id': int(data['t']),
            'is_buyer_maker': data['m']
        }
    
    async def listen(self):
        """Main loop to listen for incoming messages"""
        while True:
            try:
                if not self.websocket:
                    success = await self.connect()
                    if not success:
                        success = await self._reconnect()
                        if not success:
                            # Give up permanently
                            logger.error("Failed to establish connection. Exiting listen loop.")
                            return
                        continue
                
                # Receive message
                message = await self.websocket.recv()
                data = json.loads(message)
                
                # Parse tick data
                tick = self._parse_tick_data(data)
                
                # Send to callback
                await self.callback(tick)
                
            except websockets.exceptions.ConnectionClosed:
                logger.warning("WebSocket connection closed unexpectedly")
                self.websocket = None
                success = await self._reconnect()
                if not success:
                    logger.error("Failed to reconnect. Exiting listen loop.")
                    return
                
            except json.JSONDecodeError as e:
                logger.error(f"Failed to decode JSON: {e}")
                
            except Exception as e:
                logger.error(f"Error in listen loop: {e}")
                await asyncio.sleep(1)
    
    async def start(self):
        """Start the WebSocket client"""
        logger.info(f"Starting WebSocket client for symbols: {self.symbols}")
        await self.listen()
    
    def add_symbol(self, symbol: str):
        """
        Add a new symbol to the stream (requires reconnection)
        Note: This is a simplified version. In production, use Binance's 
        subscribe/unsubscribe methods for dynamic symbol management.
        """
        symbol = symbol.lower()
        if symbol not in self.symbols:
            self.symbols.append(symbol)
            self.ws_url = self._build_stream_url()
            logger.info(f"Added symbol: {symbol}")
    
    def remove_symbol(self, symbol: str):
        """Remove a symbol from the stream"""
        symbol = symbol.lower()
        if symbol in self.symbols:
            self.symbols.remove(symbol)
            self.ws_url = self._build_stream_url()
            logger.info(f"Removed symbol: {symbol}")


# Example usage
async def example_callback(tick: dict):
    """Example callback function"""
    print(f"Received tick: {tick['symbol']} @ {tick['price']}")


async def main():
    """Test the WebSocket client"""
    client = BinanceWebSocketClient(
        symbols=config.DEFAULT_SYMBOLS,
        callback=example_callback
    )
    await client.start()


if __name__ == "__main__":
    asyncio.run(main())