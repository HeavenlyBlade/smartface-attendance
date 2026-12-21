"""
tests/test_config_opencv.py -- Configuration tests for OpenCV settings

Tests that OpenCV-related configuration variables are correctly loaded and validated.
"""

import pytest
import os
from unittest.mock import patch


class TestOpenCVConfigDefaults:
    """Test default configuration values"""
    
    def test_opencv_prefilter_default(self):
        """Verify USE_OPENCV_PREFILTER defaults to True"""
        # Reload config to get fresh defaults
        import importlib
        import config
        importlib.reload(config)
        
        assert hasattr(config, 'USE_OPENCV_PREFILTER')
        assert config.USE_OPENCV_PREFILTER is True
    
    def test_brightness_thresholds_default(self):
        """Verify brightness thresholds have correct defaults"""
        import config
        
        assert hasattr(config, 'MIN_BRIGHTNESS')
        assert hasattr(config, 'MAX_BRIGHTNESS')
        assert config.MIN_BRIGHTNESS == 40
        assert config.MAX_BRIGHTNESS == 220
    
    def test_blur_threshold_default(self):
        """Verify blur threshold has correct default"""
        import config
        
        assert hasattr(config, 'MIN_BLUR_THRESHOLD')
        assert config.MIN_BLUR_THRESHOLD == 100
    
    def test_face_size_thresholds_default(self):
        """Verify face size thresholds have correct defaults"""
        import config
        
        assert hasattr(config, 'MIN_FACE_SIZE_PCT')
        assert hasattr(config, 'MAX_FACE_SIZE_PCT')
        assert config.MIN_FACE_SIZE_PCT == 10.0
        assert config.MAX_FACE_SIZE_PCT == 70.0


class TestOpenCVConfigEnvOverride:
    """Test environment variable overrides"""
    
    def test_prefilter_env_override_true(self):
        """Verify USE_OPENCV_PREFILTER can be enabled via env"""
        with patch.dict(os.environ, {'USE_OPENCV_PREFILTER': '1'}):
            import importlib
            import config
            importlib.reload(config)
            
            assert config.USE_OPENCV_PREFILTER is True
    
    def test_prefilter_env_override_false(self):
        """Verify USE_OPENCV_PREFILTER can be disabled via env"""
        with patch.dict(os.environ, {'USE_OPENCV_PREFILTER': '0'}):
            import importlib
            import config
            importlib.reload(config)
            
            assert config.USE_OPENCV_PREFILTER is False
    
    def test_prefilter_env_string_true(self):
        """Verify USE_OPENCV_PREFILTER accepts 'true' string"""
        with patch.dict(os.environ, {'USE_OPENCV_PREFILTER': 'true'}):
            import importlib
            import config
            importlib.reload(config)
            
            assert config.USE_OPENCV_PREFILTER is True
    
    def test_brightness_env_override(self):
        """Verify brightness thresholds can be overridden via env"""
        with patch.dict(os.environ, {
            'MIN_BRIGHTNESS': '50',
            'MAX_BRIGHTNESS': '200'
        }):
            import importlib
            import config
            importlib.reload(config)
            
            assert config.MIN_BRIGHTNESS == 50
            assert config.MAX_BRIGHTNESS == 200
    
    def test_blur_threshold_env_override(self):
        """Verify blur threshold can be overridden via env"""
        with patch.dict(os.environ, {'MIN_BLUR_THRESHOLD': '150'}):
            import importlib
            import config
            importlib.reload(config)
            
            assert config.MIN_BLUR_THRESHOLD == 150
    
    def test_face_size_env_override(self):
        """Verify face size thresholds can be overridden via env"""
        with patch.dict(os.environ, {
            'MIN_FACE_SIZE_PCT': '15.0',
            'MAX_FACE_SIZE_PCT': '80.0'
        }):
            import importlib
            import config
            importlib.reload(config)
            
            assert config.MIN_FACE_SIZE_PCT == 15.0
            assert config.MAX_FACE_SIZE_PCT == 80.0


class TestOpenCVConfigTypes:
    """Test type conversion and validation"""
    
    def test_bool_type_conversion(self):
        """Verify boolean values correctly parsed from strings"""
        test_cases = [
            ('1', True),
            ('0', False),
            ('true', True),
            ('false', False),
            ('yes', True),
            ('no', False),
        ]
        
        for env_val, expected in test_cases:
            with patch.dict(os.environ, {'USE_OPENCV_PREFILTER': env_val}):
                import importlib
                import config
                importlib.reload(config)
                
                # Note: config.py uses .lower() in ("1", "true", "yes")
                # so "false" and "no" and "0" all evaluate to False
                if env_val.lower() in ("1", "true", "yes"):
                    assert config.USE_OPENCV_PREFILTER is True
                else:
                    assert config.USE_OPENCV_PREFILTER is False
    
    def test_int_type_conversion(self):
        """Verify integer values correctly parsed from strings"""
        with patch.dict(os.environ, {
            'MIN_BRIGHTNESS': '45',
            'MAX_BRIGHTNESS': '215',
            'MIN_BLUR_THRESHOLD': '120'
        }):
            import importlib
            import config
            importlib.reload(config)
            
            assert isinstance(config.MIN_BRIGHTNESS, int)
            assert isinstance(config.MAX_BRIGHTNESS, int)
            assert isinstance(config.MIN_BLUR_THRESHOLD, int)
            
            assert config.MIN_BRIGHTNESS == 45
            assert config.MAX_BRIGHTNESS == 215
            assert config.MIN_BLUR_THRESHOLD == 120
    
    def test_float_type_conversion(self):
        """Verify float values correctly parsed from strings"""
        with patch.dict(os.environ, {
            'MIN_FACE_SIZE_PCT': '12.5',
            'MAX_FACE_SIZE_PCT': '75.0'
        }):
            import importlib
            import config
            importlib.reload(config)
            
            assert isinstance(config.MIN_FACE_SIZE_PCT, float)
            assert isinstance(config.MAX_FACE_SIZE_PCT, float)
            
            assert config.MIN_FACE_SIZE_PCT == 12.5
            assert config.MAX_FACE_SIZE_PCT == 75.0


class TestOpenCVConfigValidation:
    """Test configuration value ranges and consistency"""
    
    def test_brightness_range_valid(self):
        """Verify brightness thresholds are within valid range (0-255)"""
        import config
        
        assert 0 <= config.MIN_BRIGHTNESS <= 255
        assert 0 <= config.MAX_BRIGHTNESS <= 255
        assert config.MIN_BRIGHTNESS < config.MAX_BRIGHTNESS
    
    def test_blur_threshold_positive(self):
        """Verify blur threshold is positive"""
        import config
        
        assert config.MIN_BLUR_THRESHOLD > 0
    
    def test_face_size_range_valid(self):
        """Verify face size thresholds are within valid range (0-100%)"""
        import config
        
        assert 0 <= config.MIN_FACE_SIZE_PCT <= 100
        assert 0 <= config.MAX_FACE_SIZE_PCT <= 100
        assert config.MIN_FACE_SIZE_PCT < config.MAX_FACE_SIZE_PCT
    
    def test_insightface_config_present(self):
        """Verify InsightFace configuration is present (for integration)"""
        import config
        
        # OpenCV works alongside InsightFace
        assert hasattr(config, 'USE_INSIGHTFACE')
        assert hasattr(config, 'INSIGHTFACE_THRESHOLD')


class TestConfigCompatibility:
    """Test backward compatibility with existing config"""
    
    def test_legacy_brightness_threshold_still_exists(self):
        """Verify legacy BRIGHTNESS_THRESHOLD still exists for backward compat"""
        import config
        
        # Legacy setting should still exist
        assert hasattr(config, 'BRIGHTNESS_THRESHOLD')
        assert isinstance(config.BRIGHTNESS_THRESHOLD, int)
    
    def test_all_expected_config_vars_present(self):
        """Verify all expected config variables are present"""
        import config
        
        required_vars = [
            'USE_OPENCV_PREFILTER',
            'MIN_BRIGHTNESS',
            'MAX_BRIGHTNESS',
            'MIN_BLUR_THRESHOLD',
            'MIN_FACE_SIZE_PCT',
            'MAX_FACE_SIZE_PCT',
            'USE_INSIGHTFACE',
            'INSIGHTFACE_THRESHOLD',
            'TOLERANCE',
            'SECRET_KEY',
        ]
        
        for var in required_vars:
            assert hasattr(config, var), f"Missing config variable: {var}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
