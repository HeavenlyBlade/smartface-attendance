"""
E2E Environment Test Script for SmartFace
Tests all critical imports and configurations
"""

import sys
import os

def test_imports():
    """Test all critical package imports"""
    print("=" * 60)
    print("TESTING PACKAGE IMPORTS")
    print("=" * 60)
    
    tests = [
        ("Flask", lambda: __import__('flask')),
        ("Flask-Caching", lambda: __import__('flask_caching')),
        ("Flask-SocketIO", lambda: __import__('flask_socketio')),
        ("Flask-Limiter", lambda: __import__('flask_limiter')),
        ("Pillow", lambda: __import__('PIL')),
        ("Werkzeug", lambda: __import__('werkzeug')),
        ("python-dotenv", lambda: __import__('dotenv')),
        ("python-socketio", lambda: __import__('socketio')),
        ("waitress", lambda: __import__('waitress')),
        ("reportlab", lambda: __import__('reportlab')),
        ("hypothesis", lambda: __import__('hypothesis')),
        ("pytest", lambda: __import__('pytest')),
        ("psycopg2-binary", lambda: __import__('psycopg2')),
        ("opencv-python-headless", lambda: __import__('cv2')),
        ("numpy", lambda: __import__('numpy')),
        ("insightface", lambda: __import__('insightface')),
        ("onnxruntime", lambda: __import__('onnxruntime')),
        ("scikit-image", lambda: __import__('skimage')),
    ]
    
    passed = 0
    failed = []
    
    for name, test_func in tests:
        try:
            test_func()
            print(f"✓ {name}")
            passed += 1
        except Exception as e:
            print(f"✗ {name}: {str(e)}")
            failed.append(name)
    
    print(f"\n{passed}/{len(tests)} imports successful")
    if failed:
        print(f"Failed: {', '.join(failed)}")
    
    return len(failed) == 0

def test_versions():
    """Test Python and key package versions"""
    print("\n" + "=" * 60)
    print("PACKAGE VERSIONS")
    print("=" * 60)
    
    print(f"Python: {sys.version}")
    
    try:
        import flask
        print(f"Flask: {flask.__version__}")
    except:
        pass
    
    try:
        import numpy
        print(f"NumPy: {numpy.__version__}")
    except:
        pass
    
    try:
        import cv2
        print(f"OpenCV: {cv2.__version__}")
    except:
        pass
    
    try:
        import insightface
        print(f"InsightFace: {insightface.__version__}")
    except:
        pass
    
    try:
        import onnxruntime
        print(f"ONNX Runtime: {onnxruntime.__version__}")
    except:
        pass

def test_insightface_models():
    """Test InsightFace models directory"""
    print("\n" + "=" * 60)
    print("INSIGHTFACE MODELS")
    print("=" * 60)
    
    models_dir = os.path.expanduser("~/.insightface/models/")
    
    if os.path.exists(models_dir):
        print(f"✓ Models directory exists: {models_dir}")
        # List models if directory exists
        try:
            models = os.listdir(models_dir)
            if models:
                print(f"  Found models: {', '.join(models)}")
            else:
                print("  Directory is empty")
        except:
            pass
    else:
        print(f"⚠ Models directory does NOT exist: {models_dir}")
        print("  buffalo_l models (~150MB) will be downloaded on first app run")
        print("  This requires internet connection")

def test_app_imports():
    """Test SmartFace app-specific imports"""
    print("\n" + "=" * 60)
    print("SMARTFACE APP IMPORTS")
    print("=" * 60)
    
    # Check if app files exist
    app_files = [
        "app.py",
        "config.py",
        "routes/api.py",
        "routes/auth.py",
        "services/face_service.py",
    ]
    
    for file in app_files:
        if os.path.exists(file):
            print(f"✓ {file} exists")
        else:
            print(f"✗ {file} NOT FOUND")

if __name__ == "__main__":
    print("\nSmartFace E2E Environment Test")
    print("Repository: C:\\Users\\Asus\\Desktop\\SmartFace")
    print("Branch: main (commit 0556517)\n")
    
    all_ok = True
    
    # Run tests
    if not test_imports():
        all_ok = False
    
    test_versions()
    test_insightface_models()
    test_app_imports()
    
    # Final summary
    print("\n" + "=" * 60)
    if all_ok:
        print("✓ ALL CRITICAL TESTS PASSED")
        print("\nEnvironment is ready for E2E testing!")
        print("\nNote: InsightFace buffalo_l models will download (~150MB)")
        print("      on first run if not already present.")
    else:
        print("✗ SOME TESTS FAILED")
        print("\nPlease review the errors above.")
    print("=" * 60)
    
    sys.exit(0 if all_ok else 1)
