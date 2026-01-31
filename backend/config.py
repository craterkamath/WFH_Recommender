"""
Configuration module for WFH Planner
Loads configuration from environment variables and config files.
"""
import os
import json
from pathlib import Path

class Config:
    """Configuration class with sensible defaults"""

    # Policy settings - can be overridden by environment variables or config file
    MIN_DAYS_PER_WEEK = int(os.getenv('WFH_MIN_DAYS_PER_WEEK', '4'))
    ROLLING_WINDOW_WEEKS = int(os.getenv('WFH_ROLLING_WINDOW_WEEKS', '12'))
    BEST_WEEKS_TO_COUNT = int(os.getenv('WFH_BEST_WEEKS_TO_COUNT', '8'))

    # Flask settings
    DEBUG = os.getenv('FLASK_DEBUG', 'True').lower() == 'true'
    PORT = int(os.getenv('FLASK_PORT', '5000'))
    HOST = os.getenv('FLASK_HOST', '127.0.0.1')

    # Default holidays
    DEFAULT_HOLIDAYS = []

    @classmethod
    def load_default_holidays(cls, holidays_file='holidays.json'):
        """Load default holidays from JSON file"""
        holidays_path = Path(holidays_file)

        if holidays_path.exists():
            with open(holidays_path, 'r') as f:
                cls.DEFAULT_HOLIDAYS = json.load(f)

        return cls.DEFAULT_HOLIDAYS

    @classmethod
    def load_from_file(cls, config_file='config.json'):
        """Load configuration from JSON file"""
        config_path = Path(config_file)

        if config_path.exists():
            with open(config_path, 'r') as f:
                config_data = json.load(f)

            # Update class attributes from config file
            if 'policy' in config_data:
                policy = config_data['policy']
                cls.MIN_DAYS_PER_WEEK = policy.get('min_days_per_week', cls.MIN_DAYS_PER_WEEK)
                cls.ROLLING_WINDOW_WEEKS = policy.get('rolling_window_weeks', cls.ROLLING_WINDOW_WEEKS)
                cls.BEST_WEEKS_TO_COUNT = policy.get('best_weeks_to_count', cls.BEST_WEEKS_TO_COUNT)

            if 'flask' in config_data:
                flask_config = config_data['flask']
                cls.DEBUG = flask_config.get('debug', cls.DEBUG)
                cls.PORT = flask_config.get('port', cls.PORT)
                cls.HOST = flask_config.get('host', cls.HOST)

    @classmethod
    def validate_policy(cls):
        """Validate that policy parameters are sensible"""
        errors = []

        if cls.MIN_DAYS_PER_WEEK < 1 or cls.MIN_DAYS_PER_WEEK > 5:
            errors.append(f"MIN_DAYS_PER_WEEK must be between 1 and 5, got {cls.MIN_DAYS_PER_WEEK}")

        if cls.ROLLING_WINDOW_WEEKS < 4:
            errors.append(f"ROLLING_WINDOW_WEEKS must be at least 4, got {cls.ROLLING_WINDOW_WEEKS}")

        if cls.BEST_WEEKS_TO_COUNT < 1:
            errors.append(f"BEST_WEEKS_TO_COUNT must be at least 1, got {cls.BEST_WEEKS_TO_COUNT}")

        if cls.BEST_WEEKS_TO_COUNT > cls.ROLLING_WINDOW_WEEKS:
            errors.append(f"BEST_WEEKS_TO_COUNT ({cls.BEST_WEEKS_TO_COUNT}) cannot exceed "
                         f"ROLLING_WINDOW_WEEKS ({cls.ROLLING_WINDOW_WEEKS})")

        if errors:
            raise ValueError("\n".join(errors))

    @classmethod
    def get_policy_dict(cls):
        """Return policy settings as a dictionary"""
        return {
            'min_days_per_week': cls.MIN_DAYS_PER_WEEK,
            'rolling_window_weeks': cls.ROLLING_WINDOW_WEEKS,
            'best_weeks_to_count': cls.BEST_WEEKS_TO_COUNT,
            'worst_weeks_to_drop': cls.ROLLING_WINDOW_WEEKS - cls.BEST_WEEKS_TO_COUNT
        }
