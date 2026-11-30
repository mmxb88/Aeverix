#!/usr/bin/env python3
"""Explicit Live-only Professional advisor entry point; offline operation."""
import sys
from advisor import _main


def main():
    def live_verify(license_path, trust_path):
        from live_license_guard import verify_live_files
        return verify_live_files(license_path, trust_path)
    return _main(live_verify)


if __name__ == '__main__':
    sys.exit(main())
