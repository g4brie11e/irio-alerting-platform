"""
Async database handlers for distributed services.

Provides async versions of database operations using asyncpg.
"""

import os
import asyncpg
from typing import List, Dict, Any, Optional
from share.logic import gen_relevant_rounds, detect_incidents


async def get_db_pool() -> asyncpg.Pool:
    """
    Create an asyncpg connection pool.
    
    Returns:
        asyncpg.Pool instance
    """
    return await asyncpg.create_pool(
        host=os.getenv('DB_HOST'),
        port=int(os.getenv('DB_PORT', 5432)),
        user=os.getenv('DB_USER'),
        password=os.getenv('DB_PASSWORD'),
        database=os.getenv('DB_NAME'),
        min_size=2,
        max_size=20
    )


async def get_db_connection() -> asyncpg.Connection:
    """
    Get a single async database connection.
    
    Returns:
        asyncpg.Connection instance
    """
    return await asyncpg.connect(
        host=os.getenv('DB_HOST'),
        port=int(os.getenv('DB_PORT', 5432)),
        user=os.getenv('DB_USER'),
        password=os.getenv('DB_PASSWORD'),
        database=os.getenv('DB_NAME')
    )


async def evaluate_incidents_async(pool: asyncpg.Pool, user_id: str) -> List[Dict[str, Any]]:
    """
    Async version of evaluate_incidents.
    
    Evaluates all incidents for a user based on recent timeseries data.
    Returns a list of triggered incidents with their details.
    """
    async with pool.acquire() as conn:
        # Get user data
        user_row = await conn.fetchrow(
            'SELECT probing_frequency_s FROM users WHERE user_id = $1',
            user_id
        )
        if not user_row:
            return []        
        probing_freq_s = int(user_row['probing_frequency_s'])

        # Get monitored endpoints
        endpoints = await conn.fetch(
            'SELECT endpoint_url FROM health_endpoints WHERE user_id = $1',
            user_id
        )
        
        # Get incident specs
        incidents = await conn.fetch(
            'SELECT * FROM incidents WHERE user_id = $1',
            user_id
        )
        
        if not incidents:
            return []
        
        # Get the current round
        last_round_row = await conn.fetchrow('SELECT max(round_id) as max_round FROM rounds')
        last_round = int(last_round_row['max_round'])

        all_rounds = gen_relevant_rounds(incidents, last_round, probing_freq_s)

        # Get all required timeseries data
        timeseries = await conn.fetch('''
            SELECT endpoint_url, latency_ms, response_code, timeout, round_id
            FROM timeseries
            WHERE user_id = $1 AND round_id >= $2
            ORDER BY round_id DESC
        ''', user_id, all_rounds[-1])
        
        return detect_incidents(endpoints, incidents, timeseries, all_rounds, last_round)
