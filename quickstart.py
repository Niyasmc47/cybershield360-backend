#!/usr/bin/env python3
"""
Quick Start Script - Setup MongoDB Atlas and run the server

Usage:
    python quickstart.py
"""

import os
import sys
import subprocess
from pathlib import Path

def print_header(text):
    print(f"\n{'='*50}")
    print(f"  {text}")
    print(f"{'='*50}\n")

def check_python_version():
    if sys.version_info < (3, 8):
        print("❌ Python 3.8+ required")
        sys.exit(1)
    print(f"✓ Python {sys.version_info.major}.{sys.version_info.minor}")

def check_env_file():
    """Check if .env file exists"""
    if not Path('.env').exists():
        print("❌ .env file not found!")
        if Path('.env.example').exists():
            print("📋 Creating .env from template...")
            with open('.env.example', 'r') as src:
                with open('.env', 'w') as dst:
                    dst.write(src.read())
            print("✓ .env created - please edit with your MongoDB URI")
        return False
    return True

def setup_venv():
    """Setup Python virtual environment"""
    if not Path('venv').exists():
        print("📦 Creating virtual environment...")
        subprocess.run([sys.executable, '-m', 'venv', 'venv'], check=True)
    
    # Activate venv
    if os.name == 'nt':  # Windows
        activate_script = 'venv\\Scripts\\activate.bat'
    else:  # Unix
        activate_script = 'venv/bin/activate'
    
    return activate_script

def install_dependencies():
    """Install required packages"""
    print("📥 Installing dependencies...")
    
    if os.name == 'nt':  # Windows
        pip_cmd = 'venv\\Scripts\\pip'
    else:
        pip_cmd = 'venv/bin/pip'
    
    subprocess.run([pip_cmd, 'install', '-r', 'requirements.txt'], check=True)
    print("✓ Dependencies installed")

def verify_mongodb_connection():
    """Verify MongoDB connection"""
    print("\n🔍 Testing MongoDB connection...")
    
    try:
        from pymongo import MongoClient
        from dotenv import load_dotenv
        
        load_dotenv()
        uri = os.getenv('MONGODB_URI')
        
        if not uri or uri == 'mongodb+srv://username:password@...':
            print("⚠️  MongoDB URI not configured in .env")
            print("   Get it from: https://www.mongodb.com/cloud/atlas")
            return False
        
        client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        client.server_info()  # Trigger connection
        print("✓ MongoDB connection successful!")
        return True
    except Exception as e:
        print(f"❌ MongoDB connection failed: {e}")
        print("   Setup instructions:")
        print("   1. Go to https://www.mongodb.com/cloud/atlas")
        print("   2. Create a free cluster")
        print("   3. Get connection string from 'Connect' → 'Drivers'")
        print("   4. Update MONGODB_URI in .env")
        return False

def main():
    print_header("🛡️  CyberShield 360 - Backend Setup")
    
    # Check Python
    print("Checking Python version...")
    check_python_version()
    
    # Check/create .env
    print("\nChecking configuration...")
    env_ok = check_env_file()
    if not env_ok:
        print("\n⚠️  Please edit .env with your MongoDB connection string")
        print("   Then run this script again")
        return
    
    # Setup venv
    print("\nSetting up environment...")
    activate_script = setup_venv()
    
    # Install dependencies
    install_dependencies()
    
    # Verify MongoDB
    if not verify_mongodb_connection():
        print("\n⚠️  MongoDB not configured. Can't start server.")
        print("   Please setup MongoDB first, then run:")
        if os.name == 'nt':
            print("   venv\\Scripts\\activate && python app.py")
        else:
            print("   source venv/bin/activate && python app.py")
        return
    
    # Start server
    print_header("✓ Setup Complete")
    print("Starting Flask server...\n")
    
    if os.name == 'nt':  # Windows
        os.system('venv\\Scripts\\activate && python app.py')
    else:  # Unix
        os.system('source venv/bin/activate && python app.py')

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Goodbye!")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)
