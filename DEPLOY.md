# 🚀 Deploy PQBank to GitHub + Render

## STEP 1: GitHub Setup (5 minutes)

```bash
# 1. Initialize git
cd pqbank
git init

# 2. Add all files
git add .

# 3. Commit
git commit -m "Initial commit - PQBank Security Platform"

# 4. Create GitHub repo (via browser or CLI)
# Go to: https://github.com/new
# Name: pqbank
# Click "Create repository"

# 5. Connect and push
git remote add origin https://github.com/YOUR_USERNAME/pqbank.git
git branch -M main
git push -u origin main
```

## STEP 2: Render Deployment (10 minutes)

1. **Go to**: https://dashboard.render.com
2. **Sign up** with GitHub
3. **Click**: "New +" → "Web Service"
4. **Connect**: Select your `pqbank` GitHub repo
5. **Configure**:
   - **Name**: pqbank-backend
   - **Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port 10000`
6. **Add Environment Variables**:
   - `DATABASE_URL`: Will be auto-added by PostgreSQL
   - `SECRET_KEY`: Click "Generate" button
   - `CORS_ORIGINS`: `*`
7. **Click**: "Create Web Service"

## STEP 3: Add Database (Required)

1. In Render Dashboard, click **"New +"** → **"PostgreSQL"**
2. **Name**: pqbank-db
3. **Plan**: Free
4. **Click**: "Create Database"
5. **Copy** the "Internal Database URL" 
6. **Go back** to your Web Service → Environment
7. **Add**: `DATABASE_URL` = (paste the URL)

## STEP 4: Update Contract Address

1. Deploy contract locally or use existing address
2. In Render Environment, add:
   - `CONTRACT_ADDRESS`: `0x050A8Adb60A4422D696D87E71b6bCdAa805bfB2a`
   - `GANACHE_URL`: Your Ganache URL

## STEP 5: Verify Deployment

```bash
# Check health
curl https://pqbank-backend.onrender.com/api/health

# Open in browser
https://pqbank-backend.onrender.com/sender.html
```

## 📋 Files Created

- `.gitignore` - Excludes venv, cache, models
- `render.yaml` - Render blueprint (optional)
- `DEPLOY.md` - This guide

## 🔧 Post-Deployment

- **Custom Domain**: Settings → Custom Domain
- **Auto-deploy**: Enabled by default on git push
- **Logs**: Dashboard → Logs tab

## ⚠️ Important Notes

1. **Models folder**: Large .pkl files excluded from git
   - Upload separately or train on Render
   
2. **Ganache**: Needs external access or use Infura/Alchemy

3. **Database**: Free tier sleeps after 90 days inactivity

4. **Secrets**: Never commit `.env` files!

---

**🎉 Your app will be live at: `https://pqbank-backend.onrender.com`**
