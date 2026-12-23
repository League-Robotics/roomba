#!/bin/sh
# KiCad's own Python, without its shutdown noise
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 "$@" 2>&1 | grep -v 'memory leak\|assert ""traits""'
