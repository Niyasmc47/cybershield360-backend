# CyberShield 360 - Multiplayer Backend

A Flask + SocketIO backend for 1v1 multiplayer games with real-time synchronization, scoring system, and MongoDB integration.

## Features

- **User Authentication**: JWT-based register/login
- **1v1 Real-time Multiplayer**: WebSocket-powered simultaneous gameplay
- **Dynamic Scoring**: 
  - Start: 0 points
  - Correct answer: +10 points
  - Wrong answer: -5 points
  - Time penalty: -1 point per 5 seconds over (within 30-second limit)
- **Question Pool**: 10 random questions per match (phishing, puzzles, IQ tests)
- **Leaderboard**: Track top players by score and wins
- **Match History**: Full game stats and history per user
- **MongoDB Persistence**: All matches, users, and stats stored

## Setup

### 1. MongoDB Atlas (Cloud Database)

1. Go to https://www.mongodb.com/cloud/atlas
2. Create a free account
3. Create a cluster (free tier available)
4. In Security → Database Access: Create a username/password
5. In Security → Network Access: Add your IP (or 0.0.0.0 for development)
6. Click "Connect" → "Drivers" → Copy the connection string
7. Format: `mongodb+srv://username:password@cluster.xxxxx.mongodb.net/cybershield360?retryWrites=true&w=majority`

### 2. Environment Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

pip install -r requirements.txt
```

### 3. Configure Environment

```bash
cp .env.example .env
# Edit .env with your MongoDB URI and JWT_SECRET
```

Example `.env`:
```
MONGODB_URI=mongodb+srv://user:pass@cluster0.xxxxx.mongodb.net/cybershield360?retryWrites=true&w=majority
JWT_SECRET=your_secret_key_here_change_in_production
FLASK_ENV=development
FLASK_PORT=5000
CORS_ORIGIN=http://localhost:3000
```

### 4. Run Server

```bash
python app.py
```

Server runs on `http://localhost:5000`

## API Endpoints

### Authentication
- `POST /api/auth/register` - Register new user
- `POST /api/auth/login` - Login user

### User
- `GET /api/user/profile` - Get user profile (requires token)
- `GET /api/leaderboard` - Get top 20 players
- `GET /api/match/history` - Get user's match history (requires token)

### WebSocket Events
- `find_match` - Search for 1v1 opponent
- `answer` - Submit answer to question
- `connection_response` - Server acknowledgment

## Request/Response Examples

### Register
```bash
POST /api/auth/register
{
  "username": "player123",
  "email": "player@example.com",
  "password": "secure_password"
}

# Response
{
  "token": "eyJhbGciOiJIUzI1NiIs...",
  "user": {
    "_id": "507f...",
    "username": "player123",
    "email": "player@example.com",
    "stats": {
      "total_matches": 0,
      "wins": 0,
      "losses": 0,
      "highest_score": 0
    }
  }
}
```

### Login
```bash
POST /api/auth/login
{
  "email": "player@example.com",
  "password": "secure_password"
}

# Response (same as register)
```

### Get Profile
```bash
GET /api/user/profile
Authorization: Bearer <token>
```

## WebSocket Flow (Game)

1. **Find Match**
   ```javascript
   socket.emit('find_match', { token: 'jwt_token' });
   socket.on('match_started', (data) => {
     // {match_id, opponent_name, total_questions}
   });
   ```

2. **Receive Question**
   ```javascript
   socket.on('question', (data) => {
     // {question_number, total_questions, question_text, type, options, time_limit}
   });
   ```

3. **Submit Answer**
   ```javascript
   socket.emit('answer', {
     match_id: 'xxx',
     token: 'jwt_token',
     answer: 0  // index of selected option
   });
   socket.on('answer_feedback', (data) => {
     // {correct, points, explanation, your_score, opponent_score}
   });
   ```

4. **Match End**
   ```javascript
   socket.on('match_end', (data) => {
     // {player1_name, player1_score, player2_name, player2_score, winner_id}
   });
   ```

## Scoring System

| Event | Points |
|-------|--------|
| Correct answer | +10 |
| Correct in under 5s | +10 |
| Correct in 5-10s | +9 to +10 |
| Correct in 10-15s | +8 to +9 |
| Correct in 15-20s | +7 to +8 |
| Correct in 20-25s | +6 to +7 |
| Correct in 25-30s | +5 to +6 |
| Wrong answer | -5 |

- Each match: 10 questions
- Time limit: 30 seconds per question
- Players answer simultaneously

## Database Schema

### Users Collection
```javascript
{
  _id: ObjectId,
  username: String,
  email: String,
  password: String (hashed),
  created_at: Date,
  stats: {
    total_matches: Number,
    wins: Number,
    losses: Number,
    highest_score: Number
  }
}
```

### Matches Collection
```javascript
{
  match_id: String,
  player1_id: String,
  player1_name: String,
  player2_id: String,
  player2_name: String,
  player1_score: Number,
  player2_score: Number,
  player1_answers: Array,
  player2_answers: Array,
  status: String,
  created_at: Date,
  questions: Array
}
```

### Leaderboard Collection
```javascript
{
  user_id: String,
  username: String,
  score: Number,
  wins: Number
}
```

## Troubleshooting

**"MongoDB connection failed"**
- Check MONGODB_URI in .env
- Ensure IP is whitelisted in Atlas Network Access

**"CORS error"**
- Update CORS_ORIGIN in .env to match frontend URL

**"Token expired"**
- Login again to get fresh token
- Tokens valid for 24 hours (can adjust in code)

## Development

Add more questions to `questions` collection:
```python
db.questions.insert_one({
  "type": "phishing",  # or "puzzle", "iq_test"
  "question": "Question text here?",
  "options": ["Option 1", "Option 2", "Option 3", "Option 4"],
  "correct_answer": 0,  # index of correct option
  "explanation": "Why this is the correct answer"
})
```

## Production Checklist

- [ ] Change JWT_SECRET to strong random string
- [ ] Set FLASK_ENV=production
- [ ] Enable SSL/HTTPS
- [ ] Add rate limiting
- [ ] Set reasonable CORS origins
- [ ] Use MongoDB backups enabled
- [ ] Monitor active connections

---

Built with ❤️ for CyberShield 360
