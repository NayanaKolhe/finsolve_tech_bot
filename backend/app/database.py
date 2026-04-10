from __future__ import annotations

import logging
from typing import Generator

import mysql.connector
from mysql.connector import pooling

from app.config import settings

logger = logging.getLogger(__name__)

_pool = None


def get_pool():
    global _pool
    if _pool is None:
        _pool = pooling.MySQLConnectionPool(
            pool_name="finbot_pool",
            pool_size=10,
            pool_reset_session=True,
            host=settings.DB_HOST,
            port=settings.DB_PORT,
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            database=settings.DB_NAME,
            autocommit=False,
            charset="utf8mb4",
        )
        logger.info(
            "MySQL connection pool created (host=%s, db=%s)",
            settings.DB_HOST,
            settings.DB_NAME,
        )
    return _pool


def get_db() -> Generator:
    """FastAPI dependency that yields a MySQL connection from the pool."""
    pool = get_pool()
    conn = pool.get_connection()
    try:
        yield conn
    finally:
        conn.close()  # returns connection to pool


def create_tables() -> None:
    """Create all tables if they don't exist."""
    conn = mysql.connector.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
        charset="utf8mb4",
    )
    cursor = conn.cursor()

    # users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(50) UNIQUE NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL,
            hashed_password VARCHAR(255) NOT NULL,
            role ENUM('employee','finance','engineering','marketing','hr','c_level') NOT NULL DEFAULT 'employee',
            department VARCHAR(100) NOT NULL DEFAULT 'General',
            is_active TINYINT(1) NOT NULL DEFAULT 1,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)

    # documents table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INT AUTO_INCREMENT PRIMARY KEY,
            filename VARCHAR(255) NOT NULL,
            original_filename VARCHAR(255) NOT NULL,
            collection ENUM('general','finance','engineering','marketing','hr') NOT NULL,
            file_path VARCHAR(500) NOT NULL,
            file_size INT NOT NULL DEFAULT 0,
            status ENUM('pending','processing','completed','failed') NOT NULL DEFAULT 'pending',
            qdrant_collection VARCHAR(100),
            chunk_count INT,
            ingested_at DATETIME,
            uploaded_by INT,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (uploaded_by) REFERENCES users(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)

    # query_logs table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS query_logs (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            query_text TEXT NOT NULL,
            route_taken VARCHAR(100),
            collections_searched VARCHAR(500),
            response_summary TEXT,
            guardrail_triggered TINYINT(1) NOT NULL DEFAULT 0,
            guardrail_type VARCHAR(50),
            latency_ms INT,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)

    # sessions table (rate limiting)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT UNIQUE NOT NULL,
            query_count INT NOT NULL DEFAULT 0,
            session_start DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            last_query_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)

    conn.commit()
    cursor.close()
    conn.close()
    logger.info("All tables created/verified")


def get_raw_connection():
    """Get a direct connection (not from pool) — used in scripts."""
    return mysql.connector.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
        charset="utf8mb4",
        autocommit=False,
    )
