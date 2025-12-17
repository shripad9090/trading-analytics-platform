"""
Main application entry point
Run this file to start the backend services
"""
import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from loguru import logger
import config
from backend.data_storage import DatabaseManager
from backend.data_ingestion import DataIngestionPipeline
from backend.resampler import ResamplerService
from backend.api_server import app, socketio

# Setup logging
logger.remove()  # Remove default handler
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
    level=config.LOG_LEVEL
)
logger.add(
    config.LOG_FILE,
    format=config.LOG_FORMAT,
    level=config.LOG_LEVEL,
    rotation="100 MB"
)


class TradingAnalyticsApp:
    """Main application orchestrator"""
    
    def __init__(self):
        logger.info("=" * 70)
        logger.info("TRADING ANALYTICS PLATFORM - INITIALIZING")
        logger.info("=" * 70)
        
        # Initialize database
        logger.info("Initializing database...")
        self.db = DatabaseManager()
        logger.success("Database initialized")
        
        # Initialize services (but don't start them yet)
        logger.info("Creating ingestion pipeline...")
        self.ingestion_pipeline = DataIngestionPipeline(
            symbols=config.DEFAULT_SYMBOLS,
            db_manager=self.db
        )
        
        logger.info("Creating resampler service...")
        self.resampler = ResamplerService(
            db_manager=self.db,
            symbols=config.DEFAULT_SYMBOLS
        )
        
        self.backend_task = None
    
    async def run_backend_services(self):
        """Run all backend async services"""
        logger.info("Starting backend services...")
        
        tasks = [
            asyncio.create_task(self.ingestion_pipeline.start(), name="ingestion"),
            asyncio.create_task(self.resampler.start(), name="resampler"),
        ]
        
        logger.success("Backend services started")
        
        try:
            await asyncio.gather(*tasks)
        except Exception as e:
            logger.error(f"Backend service error: {e}")
            raise
    
    def start(self):
        """Start all application components"""
        logger.info("=" * 70)
        logger.info("STARTING TRADING ANALYTICS PLATFORM")
        logger.info("=" * 70)
        
        logger.info(f"API Server will run at: http://localhost:{config.API_PORT}")
        logger.info(f"Frontend command: streamlit run frontend/app.py --server.port {config.FRONTEND_PORT}")
        logger.info("=" * 70)
        
        # Start backend services in background
        import threading
        
        def run_backend():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self.run_backend_services())
            except KeyboardInterrupt:
                logger.info("Backend services stopped")
            except Exception as e:
                logger.error(f"Backend error: {e}")
            finally:
                loop.close()
        
        backend_thread = threading.Thread(target=run_backend, daemon=True)
        backend_thread.start()
        
        # Start API server (this blocks)
        logger.info("Starting Flask API server...")
        try:
            socketio.run(
                app, 
                host=config.API_HOST, 
                port=config.API_PORT, 
                debug=False,
                allow_unsafe_werkzeug=True
            )
        except KeyboardInterrupt:
            logger.info("Shutting down gracefully...")
        except Exception as e:
            logger.error(f"Server error: {e}")
            raise


def main():
    """Main entry point"""
    try:
        app = TradingAnalyticsApp()
        app.start()
    except KeyboardInterrupt:
        logger.info("Application stopped by user")
    except Exception as e:
        logger.exception(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()