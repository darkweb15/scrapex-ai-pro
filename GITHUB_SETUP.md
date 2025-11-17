# GitHub Setup Instructions

## Step 1: Create GitHub Repository

1. Go to https://github.com/new
2. Repository name: `scrapex-ai-pro`
3. Description: `Advanced Google Maps scraper with 3D UI`
4. Choose Public or Private
5. Click "Create repository"

## Step 2: Push to GitHub

Run these commands in your terminal:

```bash
cd /tmp/scrapex_app

# Add your GitHub repository as remote
git remote add origin https://github.com/YOUR_USERNAME/scrapex-ai-pro.git

# Push to GitHub
git branch -M main
git push -u origin main
```

## Step 3: Run the Application

```bash
# Install dependencies
pip install -r requirements.txt

# Run the app
streamlit run app.py
```

## Step 4: Deploy (Optional)

### Streamlit Cloud (Free)
1. Go to https://share.streamlit.io/
2. Connect your GitHub repository
3. Select `app.py` as main file
4. Deploy!

### Alternative: Heroku, AWS, or DigitalOcean

## Troubleshooting

If you get authentication errors:
```bash
# Use SSH instead
git remote set-url origin git@github.com:YOUR_USERNAME/scrapex-ai-pro.git
```

Or use GitHub CLI:
```bash
gh repo create scrapex-ai-pro --public --source=. --remote=origin --push
```
