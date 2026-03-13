# Integration Guide for Next.js Frontend

This guide shows how to integrate the Flask backend with your Next.js frontend.

## Step 1: Install Socket.IO Client

```bash
cd Cybershield360  # Your Next.js project
npm install socket.io-client
```

## Step 2: Copy Game Client

Copy `game-client.js` from backend to your frontend:

```bash
cp ../backend/game-client.js src/lib/game-client.js
```

Update `.env.local`:
```
NEXT_PUBLIC_BACKEND_URL=http://localhost:5000
```

## Step 3: Quick Integration Example

### Page: Multiplayer Game

```tsx
// src/app/multiplayer/page.tsx
'use client';

import { useEffect, useState } from 'react';
import GameClient from '@/lib/game-client';

export default function MultiplayerPage() {
  const [gameClient, setGameClient] = useState<GameClient | null>(null);
  const [gameState, setGameState] = useState({
    status: 'idle', // idle, waiting, playing, ended
    currentQuestion: null,
    questionNumber: 0,
    totalQuestions: 0,
    yourScore: 0,
    opponentName: '',
    opponentScore: 0,
    opponentAnswer: null,
    matchResult: null,
    loading: true,
    error: null
  });

  useEffect(() => {
    // Initialize game client
    const client = new GameClient();
    
    // Get token from localStorage (saved after login)
    const token = localStorage.getItem('token');
    if (!token) {
      setGameState(prev => ({ ...prev, error: 'Please login first', loading: false }));
      return;
    }

    client.connect(token, {
      onConnect: () => {
        setGameState(prev => ({ ...prev, loading: false }));
      },

      onMatchStart: (data) => {
        setGameState(prev => ({
          ...prev,
          status: 'playing',
          opponentName: data.opponent_name,
          totalQuestions: data.total_questions
        }));
      },

      onQuestion: (data) => {
        setGameState(prev => ({
          ...prev,
          currentQuestion: data,
          questionNumber: data.question_number,
          opponentAnswer: null
        }));
      },

      onAnswerFeedback: (data) => {
        setGameState(prev => ({
          ...prev,
          yourScore: data.your_score,
          opponentScore: data.opponent_score,
          opponentAnswer: data.correct ? 'Correct!' : 'Wrong!'
        }));
      },

      onMatchEnd: (data) => {
        const won = data.winner_id === localStorage.getItem('userId');
        setGameState(prev => ({
          ...prev,
          status: 'ended',
          matchResult: {
            winner: data.winner_id === localStorage.getItem('userId') ? 'You' : data.player2_name,
            yourScore: data.player1_score,
            opponentScore: data.player2_score
          }
        }));
      },

      onWaiting: (data) => {
        setGameState(prev => ({
          ...prev,
          status: 'waiting'
        }));
      },

      onError: (data) => {
        setGameState(prev => ({
          ...prev,
          error: data.message
        }));
      },

      onDisconnect: () => {
        setGameState(prev => ({
          ...prev,
          error: 'Disconnected from server'
        }));
      }
    });

    setGameClient(client);

    return () => {
      client.disconnect();
    };
  }, []);

  const handleFindMatch = () => {
    if (gameClient) {
      gameClient.findMatch();
    }
  };

  const handleAnswer = (answerIndex: number) => {
    if (gameClient) {
      gameClient.submitAnswer(answerIndex);
    }
  };

  const handlePlayAgain = () => {
    setGameState(prev => ({
      ...prev,
      status: 'idle',
      currentQuestion: null,
      yourScore: 0,
      opponentScore: 0
    }));
    handleFindMatch();
  };

  if (gameState.loading) {
    return <div>Loading...</div>;
  }

  if (gameState.error && gameState.status === 'idle') {
    return <div className="error">{gameState.error}</div>;
  }

  return (
    <div className="multiplayer-container">
      {gameState.status === 'idle' && (
        <button onClick={handleFindMatch} className="btn-primary">
          🎮 Find 1v1 Match
        </button>
      )}

      {gameState.status === 'waiting' && (
        <div className="waiting">
          <h2>⏳ Finding Opponent...</h2>
          <p>Hold tight! We're searching for a worthy opponent.</p>
        </div>
      )}

      {gameState.status === 'playing' && gameState.currentQuestion && (
        <div className="game-board">
          {/* Score Display */}
          <div className="scores">
            <div className="score-you">
              <h3>You</h3>
              <div className="score-value">{gameState.yourScore}</div>
            </div>
            <div className="score-opponent">
              <h3>{gameState.opponentName}</h3>
              <div className="score-value">{gameState.opponentScore}</div>
            </div>
          </div>

          {/* Question */}
          <div className="question-section">
            <span className="question-number">
              {gameState.questionNumber} / {gameState.totalQuestions}
            </span>
            <h2>{gameState.currentQuestion.question_text}</h2>
            <span className="question-type">{gameState.currentQuestion.type}</span>
          </div>

          {/* Answer Options */}
          <div className="options">
            {gameState.currentQuestion.options.map((option, idx) => (
              <button
                key={idx}
                onClick={() => handleAnswer(idx)}
                className="option-btn"
              >
                {option}
              </button>
            ))}
          </div>

          {/* Opponent Status */}
          {gameState.opponentAnswer && (
            <div className="opponent-status">
              Opponent answered: {gameState.opponentAnswer}
            </div>
          )}

          <div className="timer">
            ⏱️ 30 seconds
          </div>
        </div>
      )}

      {gameState.status === 'ended' && gameState.matchResult && (
        <div className="match-end">
          <h1>🏁 Match Over!</h1>
          <div className="result">
            <h2>{gameState.matchResult.winner === 'You' ? '🎉 You Won!' : `${gameState.matchResult.winner} Won`}</h2>
            <div className="final-scores">
              <div>Your Score: {gameState.matchResult.yourScore}</div>
              <div>Opponent Score: {gameState.matchResult.opponentScore}</div>
            </div>
          </div>
          <button onClick={handlePlayAgain} className="btn-primary">
            Play Again
          </button>
        </div>
      )}

      {gameState.error && gameState.status !== 'idle' && (
        <div className="error-toast">{gameState.error}</div>
      )}
    </div>
  );
}
```

## Step 4: Login Page Integration

```tsx
// src/app/auth/login/page.tsx
'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import GameClient from '@/lib/game-client';

export default function LoginPage() {
  const router = useRouter();
  const [formData, setFormData] = useState({
    email: '',
    password: ''
  });
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');

    try {
      const result = await GameClient.login(formData.email, formData.password);
      
      // Save token and user ID
      localStorage.setItem('token', result.token);
      localStorage.setItem('userId', result.user._id);
      localStorage.setItem('username', result.user.username);

      // Redirect to multiplayer page
      router.push('/multiplayer');
    } catch (err) {
      setError(err.message || 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit}>
      <input
        type="email"
        placeholder="Email"
        value={formData.email}
        onChange={(e) => setFormData({ ...formData, email: e.target.value })}
        required
      />
      <input
        type="password"
        placeholder="Password"
        value={formData.password}
        onChange={(e) => setFormData({ ...formData, password: e.target.value })}
        required
      />
      {error && <p className="error">{error}</p>}
      <button type="submit" disabled={loading}>
        {loading ? 'Logging in...' : 'Login'}
      </button>
    </form>
  );
}
```

## Step 5: Leaderboard Integration

```tsx
// src/app/leaderboard/page.tsx
'use client';

import { useEffect, useState } from 'react';
import GameClient from '@/lib/game-client';

export default function LeaderboardPage() {
  const [players, setPlayers] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    GameClient.getLeaderboard()
      .then(setPlayers)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div>Loading leaderboard...</div>;

  return (
    <div className="leaderboard">
      <h1>🏆 Top Players</h1>
      <table>
        <thead>
          <tr>
            <th>Rank</th>
            <th>Player</th>
            <th>Score</th>
            <th>Wins</th>
          </tr>
        </thead>
        <tbody>
          {players.map((player, idx) => (
            <tr key={player.user_id}>
              <td>{idx + 1}</td>
              <td>{player.username}</td>
              <td>{player.score}</td>
              <td>{player.wins}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
```

## Backend Constants

### Scoring
- Correct Answer: +10 points
- Wrong Answer: -5 points
- Time Penalty: -1 point per 5 seconds over (capped at 30 seconds per question)

### Match Format
- Questions per match: 10
- Time limit: 30 seconds per question
- Players: Simultaneous real-time

### Question Types
- `phishing` - Phishing detection
- `puzzle` - Brain teasers
- `iq_test` - IQ/logic questions

---

**Need help?** Check the Flask backend README for API details.
