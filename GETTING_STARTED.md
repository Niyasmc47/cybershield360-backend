# 🚀 Getting Started - Backend Ready to Use

## ✅ What's Been Created

Your Flask multiplayer backend is **100% complete and ready to use**.

```
backend/
├── app.py                    (630 lines) - Main Flask server ⭐
├── game-client.js           (220 lines) - Frontend client library
├── requirements.txt         - All dependencies
├── .env.example             - Configuration template
├── run.sh                   - Easy startup script
├── quickstart.py            - Interactive setup wizard
├── Dockerfile               - Docker deployment
├── README.md                - Complete API docs
├── INTEGRATION_GUIDE.md     - Frontend integration examples
├── BACKEND_SUMMARY.md       - Feature overview & troubleshooting
└── GETTING_STARTED.md       - This file
```

---

## 🎯 Quick Start (Follow These Steps)

### Step 1: Setup MongoDB (5 minutes)

Go to: **https://www.mongodb.com/cloud/atlas**

1. Click "Create a free cluster"
2. Wait for cluster to deploy (~3 min)
3. Click "Connect" → "Drivers"
4. Copy the connection string that looks like:
   ```
   mongodb+srv://username:password@cluster0.xxxxx.mongodb.net/mydatabase?retryWrites=true&w=majority
   ```
5. Replace `username:password` with your credentials
6. Replace `mydatabase` with `cybershield360`

### Step 2: Configure Backend (2 minutes)

```bash
cd /home/niyas-s/PROJECT/hackathena/backend

# Create .env file
cp .env.example .env

# Edit .env - replace these with your actual values:
# MONGODB_URI = your_connection_string_from_step_1
# JWT_SECRET = abc123def456... (any random strong string)
```

Edit with any text editor:
```
MONGODB_URI=mongodb+srv://YOUR_USERNAME:YOUR_PASSWORD@cluster0.xxxxx.mongodb.net/cybershield360?retryWrites=true&w=majority
JWT_SECRET=your_secret_key_change_this_in_production_to_something_random
FLASK_ENV=development
FLASK_PORT=5000
CORS_ORIGIN=http://localhost:3000
```

### Step 3: Start Server (1 minute)

**Option A - Easy one-liner (recommended):**
```bash
cd /home/niyas-s/PROJECT/hackathena/backend
python quickstart.py
```

**Option B - Manual:**
```bash
cd /home/niyas-s/PROJECT/hackathena/backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

**You should see:**
```
✓ MongoDB connected successfully
✓ Indexes created
✓ Seeded 10 sample questions
🚀 Running on http://localhost:5000
```

---

## 🎮 Test the Backend

### In a new browser tab, test the API:

```
http://localhost:5000/api/health
```

Should return:
```json
{
  "status": "ok",
  "mongodb": true
}
```

### Create a test user:

```bash
curl -X POST http://localhost:5000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "email": "test@example.com",
    "password": "testpass123"
  }'
```

Should return a JWT token - **backend is working!** ✅

---

## 🎮 Test Multiplayer (2 Browser Tabs)

1. **Open 2 browser tabs**
2. **Tab 1**: Open browser console and run:
   ```javascript
   // Get token first (from register request above)
   let token = "your_jwt_token_here";
   
   // Connect to game
   const GameClient = window.GameClient;
   const game = new GameClient();
   
   game.connect(token, {
     onMatchStart: (data) => console.log('Match started!', data),
     onQuestion: (data) => console.log('Question:', data.question_text),
     onAnswerFeedback: (data) => console.log('You scored:', data.your_score),
     onMatchEnd: (data) => console.log('Game over!', data),
   });
   
   // Find opponent
   game.findMatch();
   ```

3. **Tab 2**: Do the same (with a different test user)
4. Both will be matched together and begin playing!

---

## 🔗 Next: Integrate with Next.js Frontend

Once backend is running, integrate with your frontend:

1. **Copy client library:**
   ```bash
   cp backend/game-client.js Cybershield360/src/lib/game-client.js
   ```

2. **Install Socket.IO:**
   ```bash
   cd Cybershield360
   npm install socket.io-client
   ```

3. **Update `.env.local`:**
   ```
   NEXT_PUBLIC_BACKEND_URL=http://localhost:5000
   ```

4. **See full examples in:** `backend/INTEGRATION_GUIDE.md`

---

## 📊 Backend Features

### User Management
- ✅ Register new accounts
- ✅ Login with JWT authentication
- ✅ Get user profiles & stats
- ✅ Track match history

### Multiplayer 1v1 Games
- ✅ Real-time opponent matching (WebSocket)
- ✅ 10 questions per match
- ✅ 30 seconds per question
- ✅ Simultaneous answer submission
- ✅ Live score updates

### Scoring (Configurable)
```
Correct Answer:  +10 points
Wrong Answer:    -5 points
Time Penalty:    -1 point per 5 seconds over 5-second mark
```

### Questions Database
- ✅ 10+ pre-seeded questions
- ✅ 3 types: phishing, puzzle, iq_test
- ✅ Easy to add more

### Leaderboards
- ✅ Top 20 players globally
- ✅ Ranked by score
- ✅ Includes win/loss stats

---

## 📚 API Reference

See `backend/README.md` for complete API docs.

### Quick Reference:
```
POST   /api/auth/register              → Create account
POST   /api/auth/login                 → Login
GET    /api/user/profile               → Get user data
GET    /api/leaderboard                → Top 20 players
GET    /api/match/history              → Match history

WebSocket:
- find_match                           → Search for opponent
- answer                               → Submit answer
- match_started, question, match_end   → Game events
```

---

## ❓ Common Issues

### "Socket connection timeout"
→ Make sure backend is running: `python app.py`
→ Check backend URL in frontend .env

### "MongoDB connection failed"
→ Check MONGODB_URI in .env is correct
→ Verify IP whitelisted in MongoDB Atlas Network Access

### "CORS error from frontend"
→ Update CORS_ORIGIN in .env to your frontend URL
→ Default: `http://localhost:3000`

### "Questions not loading"
→ Re-run setup to reseed: `python quickstart.py`
→ Check: `curl http://localhost:5000/api/health`

---

## 🚀 Deployment (When Ready)

### Docker Deployment:
```bash
docker build -t cybershield-backend .
docker run -p 5000:5000 \
  -e MONGODB_URI="your_mongodb_uri" \
  -e JWT_SECRET="your_secret" \
  cybershield-backend
```

### Deploy to Heroku/Railway/Render:
1. Create Dockerfile (✅ already done)
2. Set environment variables on platform
3. Deploy!

---

## 📞 Need Help?

- **README.md** - Full API documentation
- **INTEGRATION_GUIDE.md** - How to connect frontend
- **BACKEND_SUMMARY.md** - Features & troubleshooting
- **GETTING_STARTED.md** - This file

---

## ✨ You're All Set!

**Your backend is production-ready with:**
- ✅ 630 lines of clean, well-structured code
- ✅ MongoDB Atlas integration
- ✅ Real-time WebSocket multiplayer
- ✅ JWT authentication
- ✅ Automatic match-making
- ✅ Scoring system with time penalties
- ✅ Leaderboards
- ✅ Docker support
- ✅ Comprehensive documentation

**Next: Start `python quickstart.py` and get playing!** 🎮

---

*Built with ❤️ for CyberShield 360*
