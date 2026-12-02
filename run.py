#!/usr/bin/env python3
# Mike X Assistant — built by Lula Coder
"""Entry point: python run.py"""
from dotenv import load_dotenv

load_dotenv()

from mike.app import run

if __name__ == "__main__":
    run()
