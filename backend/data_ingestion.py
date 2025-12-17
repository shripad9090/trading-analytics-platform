"""
Data ingestion pipeline - coordinates WebSocket and storage
"""
import asyncio
from typing import Dict, List
from collections import defaultdict
from datetime import datetime
from loguru import logger
import config
from backend.websocket_client import BinanceWebSocketClient
from backend.data_storage import DatabaseManager


class DataIngestionPipeline:
    """
    Manages real-time data ingestion from WebSocket to database
    Uses batching and async queues for efficient processing
    """
    
    def __init__(self, symbols: List[str], db_manager: DatabaseManager):
        """
        Initialize ingestion pipeline
        
        Args:
            symbols: List of trading symbols
            db_manager: Database manager instance
        """
        self.symbols = symbols
        self.db = db_manager
        self.queue = asyncio.Queue(maxsize=config.QUEUE_MAX_SIZE)
        self.batch_buffer = defaultdict(list)
        self.is_running = False
        self.ws_client = None
        
        # Statistics
        self.stats = {
            'ticks_received': 0,
            'ticks_stored': 0,
            'errors': 0,
            'last_tick_time': None
        }
    
    async def _tick_callback(self, tick: Dict):
        """
        Callback function for WebSocket client
        Puts received ticks into the queue
        """
        try:
            await self.queue.put(tick)
            self.stats['ticks_received'] += 1
            self.stats['last_tick_time'] = datetime.utcnow()
        except asyncio.QueueFull:
            logger.warning("Queue is full, dropping tick")
            self.stats['errors'] += 1
    
    async def _process_queue(self):
        """
        Process ticks from queue and batch them for database insertion
        """
        logger.info("Starting queue processor")
        
        while self.is_running:
            try:
                # Get tick from queue with timeout
                try:
                    tick = await asyncio.wait_for(
                        self.queue.get(), 
                        timeout=1.0
                    )
                except asyncio.TimeoutError:
                    # Flush any remaining batches
                    await self._flush_batches()
                    continue
                
                # Add to batch buffer
                symbol = tick['symbol']
                self.batch_buffer[symbol].append(tick)
                
                # Check if batch size reached
                if len(self.batch_buffer[symbol]) >= config.BATCH_SIZE:
                    await self._flush_batch(symbol)
                
            except Exception as e:
                logger.error(f"Error processing queue: {e}")
                self.stats['errors'] += 1
    
    async def _flush_batch(self, symbol: str):
        """Flush a single symbol's batch to database"""
        if symbol not in self.batch_buffer or not self.batch_buffer[symbol]:
            return
        
        batch = self.batch_buffer[symbol]
        try:
            # Insert batch into database (non-blocking)
            await asyncio.to_thread(
                self.db.insert_ticks_batch,
                batch
            )
            self.stats['ticks_stored'] += len(batch)
            logger.debug(f"Flushed {len(batch)} ticks for {symbol}")
            
        except Exception as e:
            logger.error(f"Error flushing batch for {symbol}: {e}")
            self.stats['errors'] += 1
        finally:
            self.batch_buffer[symbol] = []
    
    async def _flush_batches(self):
        """Flush all pending batches"""
        for symbol in list(self.batch_buffer.keys()):
            await self._flush_batch(symbol)
    
    async def _periodic_flush(self):
        """
        Periodically flush batches even if not full
        Ensures data is written regularly
        """
        while self.is_running:
            await asyncio.sleep(5)  # Flush every 5 seconds
            await self._flush_batches()
    
    async def _stats_reporter(self):
        """Periodically log statistics"""
        while self.is_running:
            await asyncio.sleep(30)  # Report every 30 seconds
            logger.info(
                f"Pipeline Stats - "
                f"Received: {self.stats['ticks_received']}, "
                f"Stored: {self.stats['ticks_stored']}, "
                f"Errors: {self.stats['errors']}, "
                f"Queue size: {self.queue.qsize()}"
            )
    
    async def start(self):
        """Start the ingestion pipeline"""
        logger.info("Starting data ingestion pipeline")
        self.is_running = True
        
        # Initialize WebSocket client
        self.ws_client = BinanceWebSocketClient(
            symbols=self.symbols,
            callback=self._tick_callback
        )
        
        # Start all tasks
        tasks = [
            asyncio.create_task(self.ws_client.start()),
            asyncio.create_task(self._process_queue()),
            asyncio.create_task(self._periodic_flush()),
            asyncio.create_task(self._stats_reporter())
        ]
        
        try:
            await asyncio.gather(*tasks)
        except Exception as e:
            logger.error(f"Pipeline error: {e}")
            await self.stop()
    
    async def stop(self):
        """Stop the ingestion pipeline"""
        logger.info("Stopping data ingestion pipeline")
        self.is_running = False
        
        # Disconnect WebSocket
        if self.ws_client:
            await self.ws_client.disconnect()
        
        # Flush remaining data
        await self._flush_batches()
        
        logger.success("Pipeline stopped gracefully")
    
    def get_stats(self) -> Dict:
        """Get current pipeline statistics"""
        return {
            **self.stats,
            'queue_size': self.queue.qsize(),
            'symbols': self.symbols
        }
    
    def add_symbol(self, symbol: str):
        """Add a new symbol to track"""
        if symbol not in self.symbols:
            self.symbols.append(symbol)
            if self.ws_client:
                self.ws_client.add_symbol(symbol)
            logger.info(f"Added symbol: {symbol}")
    
    def remove_symbol(self, symbol: str):
        """Remove a symbol from tracking"""
        if symbol in self.symbols:
            self.symbols.remove(symbol)
            if self.ws_client:
                self.ws_client.remove_symbol(symbol)
            # Flush any remaining data for this symbol
            if symbol in self.batch_buffer:
                asyncio.create_task(self._flush_batch(symbol))
            logger.info(f"Removed symbol: {symbol}")


# Standalone runner for testing
async def main():
    """Test the ingestion pipeline"""
    from loguru import logger
    
    # Setup logging
    logger.add(
        config.LOG_FILE,
        format=config.LOG_FORMAT,
        level=config.LOG_LEVEL,
        rotation="100 MB"
    )
    
    # Initialize components
    db = DatabaseManager()
    pipeline = DataIngestionPipeline(
        symbols=config.DEFAULT_SYMBOLS,
        db_manager=db
    )
    
    try:
        # Run pipeline
        await pipeline.start()
    except KeyboardInterrupt:
        logger.info("Received interrupt signal")
        await pipeline.stop()


if __name__ == "__main__":
    asyncio.run(main())