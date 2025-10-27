# app/utils/performance.py - Performance monitoring utilities

import time
import functools
from flask import current_app, g
from sqlalchemy import event
from sqlalchemy.engine import Engine


class PerformanceMonitor:
    """Performance monitoring class for database queries and functions"""

    @staticmethod
    def setup_db_monitoring():
        """Setup database query monitoring"""

        @event.listens_for(Engine, "before_cursor_execute")
        def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            """Record query start time"""
            g.query_start_time = time.time()

        @event.listens_for(Engine, "after_cursor_execute")
        def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            """Log slow queries"""
            try:
                total_time = time.time() - g.query_start_time
                threshold = current_app.config.get('SLOW_QUERY_THRESHOLD', 2.0)

                if total_time > threshold:
                    # Log slow query
                    query_summary = statement.replace('\n', ' ')[:200]
                    current_app.logger.warning(
                        f'Slow query detected: {total_time:.3f}s - {query_summary}'
                    )

                    # Store in application context for debugging
                    if not hasattr(g, 'slow_queries'):
                        g.slow_queries = []

                    g.slow_queries.append({
                        'duration': total_time,
                        'query': query_summary,
                        'timestamp': time.time()
                    })

            except AttributeError:
                # Handle case where g.query_start_time is not set
                pass

    @staticmethod
    def timing_decorator(name=None):
        """Decorator to measure function execution time"""

        def decorator(func):
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                start_time = time.time()
                try:
                    result = func(*args, **kwargs)
                    return result
                finally:
                    execution_time = time.time() - start_time
                    func_name = name or func.__name__

                    # Log if execution is slow
                    if execution_time > 1.0:  # 1 second threshold
                        current_app.logger.info(
                            f'Function {func_name} took {execution_time:.3f}s'
                        )

                    # Store in context for debugging
                    if not hasattr(g, 'function_timings'):
                        g.function_timings = []

                    g.function_timings.append({
                        'function': func_name,
                        'duration': execution_time,
                        'timestamp': time.time()
                    })

            return wrapper

        return decorator

    @staticmethod
    def get_performance_stats():
        """Get current request performance statistics"""
        stats = {
            'slow_queries': getattr(g, 'slow_queries', []),
            'function_timings': getattr(g, 'function_timings', []),
            'total_queries': len(getattr(g, 'slow_queries', [])),
            'total_functions': len(getattr(g, 'function_timings', []))
        }

        if stats['slow_queries']:
            stats['slowest_query'] = max(stats['slow_queries'], key=lambda x: x['duration'])
            stats['total_query_time'] = sum(q['duration'] for q in stats['slow_queries'])

        if stats['function_timings']:
            stats['slowest_function'] = max(stats['function_timings'], key=lambda x: x['duration'])
            stats['total_function_time'] = sum(f['duration'] for f in stats['function_timings'])

        return stats


# Memory usage monitoring
import psutil


class MemoryMonitor:
    """Memory usage monitoring"""

    @staticmethod
    def get_memory_info():
        """Get current memory usage"""
        process = psutil.Process()
        memory_info = process.memory_info()

        return {
            'rss_mb': round(memory_info.rss / 1024 / 1024, 1),  # Physical memory
            'vms_mb': round(memory_info.vms / 1024 / 1024, 1),  # Virtual memory
            'percent': round(process.memory_percent(), 1)
        }

    @staticmethod
    def log_memory_usage(threshold_mb=100):
        """Log memory usage if above threshold"""
        memory_info = MemoryMonitor.get_memory_info()

        if memory_info['rss_mb'] > threshold_mb:
            current_app.logger.warning(
                f'High memory usage: {memory_info["rss_mb"]}MB '
                f'({memory_info["percent"]}% of system)'
            )

        return memory_info


# Query optimization helpers
from sqlalchemy.orm import joinedload


class QueryOptimizer:
    """Database query optimization utilities"""

    @staticmethod
    def optimize_stopping_query(query):
        """Optimize stopping queries with eager loading"""
        return query.options(
            joinedload('unit'),
            joinedload('location'),
            joinedload('device'),
            joinedload('entered_by_user'),
            joinedload('shift_info')
        )

    @staticmethod
    def get_optimized_stoppings(**filters):
        """Get stoppings with optimized query"""
        from app.models import Stopping

        query = Stopping.query

        # Apply eager loading
        query = QueryOptimizer.optimize_stopping_query(query)

        # Apply filters
        if 'date_from' in filters:
            query = query.filter(Stopping.date >= filters['date_from'])

        if 'date_to' in filters:
            query = query.filter(Stopping.date <= filters['date_to'])

        if 'unit_id' in filters:
            query = query.filter(Stopping.unit_id == filters['unit_id'])

        if 'stop_type' in filters:
            query = query.filter(Stopping.stop_type == filters['stop_type'])

        return query


# Database health check
class DatabaseHealth:
    """Database health monitoring"""

    @staticmethod
    def check_connection():
        """Check database connection health"""
        from app import db

        try:
            # Simple query to test connection
            result = db.session.execute('SELECT 1')
            result.fetchone()
            return True, "Database connection healthy"
        except Exception as e:
            return False, f"Database connection failed: {str(e)}"

    @staticmethod
    def check_table_counts():
        """Check table record counts"""
        from app.models import User, Unit, Location, Device, Stopping, EmailNotification

        try:
            counts = {
                'users': User.query.count(),
                'units': Unit.query.count(),
                'locations': Location.query.count(),
                'devices': Device.query.count(),
                'stoppings': Stopping.query.count(),
                'email_notifications': EmailNotification.query.count()
            }
            return True, counts
        except Exception as e:
            return False, f"Table count check failed: {str(e)}"

    @staticmethod
    def get_health_report():
        """Get comprehensive database health report"""
        report = {
            'timestamp': time.time(),
            'connection': {},
            'tables': {},
            'memory': MemoryMonitor.get_memory_info()
        }

        # Check connection
        conn_healthy, conn_message = DatabaseHealth.check_connection()
        report['connection'] = {
            'healthy': conn_healthy,
            'message': conn_message
        }

        # Check tables
        tables_healthy, table_data = DatabaseHealth.check_table_counts()
        report['tables'] = {
            'healthy': tables_healthy,
            'data': table_data if tables_healthy else table_data
        }

        return report