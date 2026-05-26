#!/usr/bin/env python3
"""
Main Entry Point - Support Triage Agent

Run from project root: python code/main.py
"""

import os
import sys
from pathlib import Path

# Ensure we're running from the correct directory
os.chdir(Path(__file__).parent.parent)

# Import and run agent
from code.agent import main

if __name__ == "__main__":
    main()
