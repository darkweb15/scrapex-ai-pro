#!/bin/bash

# Quick GitHub Push Script for darkweb15

cd /tmp/scrapex_app

# Add remote with your username
git remote add origin https://github.com/darkweb15/scrapex-ai-pro.git

# Push to GitHub
git branch -M main
git push -u origin main

echo "✅ Pushed to https://github.com/darkweb15/scrapex-ai-pro"
