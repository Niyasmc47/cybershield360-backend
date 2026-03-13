from flask import Flask, request, jsonify
from flask_socketio import SocketIO, join_room, leave_room, emit
from flask_cors import CORS
import pymongo
from pymongo import MongoClient
import certifi
import os
from dotenv import load_dotenv
import jwt
import bcrypt
from datetime import datetime, timedelta, UTC
import uuid
import json
import threading
from bson import ObjectId

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('JWT_SECRET', 'dev-secret-key')
CORS(app, origins='*', supports_credentials=True)
socketio = SocketIO(
    app,
    cors_allowed_origins='*',
    async_mode='threading',
    logger=False,
    engineio_logger=False,
    ping_timeout=60,
    ping_interval=25,
)

# MongoDB Connection
MONGO_URI = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
db = None
try:
    mongo_client = MongoClient(
        MONGO_URI,
        tlsCAFile=certifi.where(),
        serverSelectionTimeoutMS=5000,
    )
    # Force an actual connection check
    mongo_client.admin.command('ping')
    db = mongo_client['cybershield360']
    print("✓ MongoDB (Atlas) connected successfully")
except Exception as e:
    print(f"⚠ Atlas connection failed ({e.__class__.__name__}): using in-memory fallback")
    try:
        import mongomock
        mongo_client = mongomock.MongoClient()
        db = mongo_client['cybershield360']
        print("✓ mongomock (in-memory) database ready")
    except Exception as me:
        print(f"✗ mongomock also failed: {me}")
        db = None

# Collections
users_col = db['users'] if db is not None else None
questions_col = db['questions'] if db is not None else None
matches_col = db['matches'] if db is not None else None
leaderboard_col = db['leaderboard'] if db is not None else None


def utc_now():
    return datetime.now(UTC)


def resolve_total_score(user):
    """Resolve a user's canonical total score with legacy fallback."""
    total_score = user.get('total_score')
    if isinstance(total_score, (int, float)):
        return int(total_score)

    stats = user.get('stats', {}) or {}
    highest_score = stats.get('highest_score', 0)
    return int(highest_score) if isinstance(highest_score, (int, float)) else 0

# ========== INITIALIZATION ==========
def init_database():
    """Seed database with sample questions and indexes"""
    
    # Sample questions
    sample_questions = [
        {
            "type": "phishing",
            "question": "Is this email asking for your password to 'verify your account'?",
            "options": ["Yes, it's suspicious", "No, it's legitimate"],
            "correct_answer": 0,
            "explanation": "Legitimate companies never ask for passwords via email."
        },
        {
            "type": "phishing",
            "question": "Which of these is NOT a sign of a phishing email?",
            "options": ["Spelling errors", "Urgent action required", "Professional formatting", "Unknown sender"],
            "correct_answer": 2,
            "explanation": "Professional formatting alone doesn't guarantee legitimacy; check the sender's email domain."
        },
        {
            "type": "phishing",
            "question": "You receive an email claiming to be from PayPal asking you to click a link. What should you do?",
            "options": ["Click immediately", "Go directly to PayPal.com without clicking", "Reply asking for confirmation", "Ignore it"],
            "correct_answer": 1,
            "explanation": "Always navigate directly to the official website, not via email links."
        },
        {
            "type": "puzzle",
            "question": "If you have a bowl with six apples and you take away three, how many do you have?",
            "options": ["0", "3", "6", "9"],
            "correct_answer": 1,
            "explanation": "You took away 3 apples, so you have 3 in your hand."
        },
        {
            "type": "puzzle",
            "question": "What has hands but cannot clap?",
            "options": ["A person", "A clock", "A statue", "A tree"],
            "correct_answer": 1,
            "explanation": "A clock has hour and minute hands but is inanimate."
        },
        {
            "type": "iq_test",
            "question": "Complete the sequence: 2, 4, 8, 16, ?",
            "options": ["24", "32", "30", "28"],
            "correct_answer": 1,
            "explanation": "Each number is doubled: 2→4→8→16→32"
        },
        {
            "type": "iq_test",
            "question": "If it takes 5 machines 5 minutes to make 5 products, how long does it take 100 machines to make 100 products?",
            "options": ["5 minutes", "100 minutes", "1 minute", "500 minutes"],
            "correct_answer": 0,
            "explanation": "Each machine takes 5 minutes per product, so 100 machines also take 5 minutes for 100 products."
        },
        {
            "type": "phishing",
            "question": "A link in an email shows 'Click here' but actually goes to a different URL. What is this called?",
            "options": ["URL spoofing", "Email spoofing", "Phishing", "Social engineering"],
            "correct_answer": 0,
            "explanation": "This is URL spoofing - where the visible text doesn't match the actual link."
        },
        {
            "type": "puzzle",
            "question": "I speak without a mouth and hear without ears. I have no body, but come alive with wind. What am I?",
            "options": ["A phone", "An echo", "Water", "Fire"],
            "correct_answer": 1,
            "explanation": "An echo repeats sound but has no physical form."
        },
        {
            "type": "iq_test",
            "question": "What comes next: A, B, D, G, ?",
            "options": ["K", "M", "L", "J"],
            "correct_answer": 0,
            "explanation": "The pattern is +1, +2, +3, +4 letters: A→B (+1)→D (+2)→G (+3)→K (+4)"
        }
    ]
    
    # Create indexes
    try:
        users_col.create_index("email", unique=True)
        questions_col.create_index("type")
        matches_col.create_index("created_at")
        leaderboard_col.create_index("score", direction=-1)
        print("✓ Indexes created")
    except:
        pass
    
    # Seed questions if empty
    try:
        if questions_col.count_documents({}) == 0:
            questions_col.insert_many(sample_questions)
            print(f"✓ Seeded {len(sample_questions)} sample questions")
    except Exception as e:
        print(f"⚠ DB seed skipped: {e}")

try:
    init_database()
except Exception as e:
    print(f"⚠ init_database failed (non-fatal): {e}")

@app.route('/', methods=['GET'])
def index():
    return jsonify({
        "status": "ok",
        "service": "CyberShield360 backend",
        "health": "/api/health"
    }), 200

@app.route('/favicon.ico', methods=['GET'])
def favicon():
    return ('', 204)

# ========== AUTH ROUTES ==========
@app.route('/api/auth/register', methods=['POST'])
def register():
    """Register a new user"""
    data = request.get_json() or {}
    email = data.get('email')
    password = data.get('password')
    username = data.get('username')
    
    if not email or not password or not username:
        return jsonify({"error": "Missing required fields"}), 400
    
    if users_col.find_one({"email": email}):
        return jsonify({"error": "Email already registered"}), 409
    
    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
    
    user = {
        "username": username,
        "email": email,
        "password": hashed,
        "created_at": utc_now(),
        "total_score": 0,
        "stats": {
            "total_matches": 0,
            "wins": 0,
            "losses": 0,
            "highest_score": 0
        }
    }
    
    result = users_col.insert_one(user)
    user_data = {
        '_id': str(result.inserted_id),
        'username': username,
        'email': email,
        'total_score': 0,
        'stats': user['stats'],
        'created_at': user['created_at'].isoformat()
    }
    
    token = jwt.encode(
        {"id": str(result.inserted_id), "email": email},
        app.config['SECRET_KEY'],
        algorithm="HS256"
    )
    
    return jsonify({"token": token, "user": user_data}), 201

@app.route('/api/auth/login', methods=['POST'])
def login():
    """Login user"""
    data = request.get_json() or {}
    email = data.get('email')
    password = data.get('password')
    
    if not email or not password:
        return jsonify({"error": "Missing email or password"}), 400
    
    user = users_col.find_one({"email": email})
    if not user:
        return jsonify({"error": "Invalid credentials"}), 401
    
    if not bcrypt.checkpw(password.encode(), user['password']):
        return jsonify({"error": "Invalid credentials"}), 401
    
    resolved_total_score = resolve_total_score(user)
    if user.get('total_score') != resolved_total_score:
        users_col.update_one(
            {"_id": user['_id']},
            {"$set": {"total_score": resolved_total_score}}
        )

    token = jwt.encode(
        {"id": str(user['_id']), "email": email},
        app.config['SECRET_KEY'],
        algorithm="HS256"
    )
    
    user_data = {
        "_id": str(user['_id']),
        "username": user['username'],
        "email": user['email'],
        "total_score": resolved_total_score,
        "stats": user.get('stats', {})
    }
    
    return jsonify({"token": token, "user": user_data}), 200

def verify_token(token):
    """Verify JWT token"""
    try:
        payload = jwt.decode(token, app.config['SECRET_KEY'], algorithms=["HS256"])
        return payload
    except:
        return None

# ========== REST API ROUTES ==========
@app.route('/api/user/profile', methods=['GET'])
def get_profile():
    """Get user profile"""
    token = request.headers.get('Authorization', '').replace('Bearer ', '')
    payload = verify_token(token)
    if not payload:
        return jsonify({"error": "Unauthorized"}), 401
    
    user = users_col.find_one({"_id": ObjectId(payload['id'])})
    if not user:
        return jsonify({"error": "User not found"}), 404

    resolved_total_score = resolve_total_score(user)
    if user.get('total_score') != resolved_total_score:
        users_col.update_one(
            {"_id": user['_id']},
            {"$set": {"total_score": resolved_total_score}}
        )
    
    return jsonify({
        "_id": str(user['_id']),
        "username": user['username'],
        "email": user['email'],
        "total_score": resolved_total_score,
        "stats": user.get('stats', {}),
        "created_at": user.get('created_at').isoformat() if user.get('created_at') else None
    }), 200

@app.route('/api/user/score', methods=['PUT'])
def update_score():
    """Save user's total accumulated score"""
    token = request.headers.get('Authorization', '').replace('Bearer ', '')
    payload = verify_token(token)
    if not payload:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json() or {}
    total_score = data.get('total_score')
    if total_score is None or not isinstance(total_score, (int, float)):
        return jsonify({"error": "Invalid score"}), 400

    users_col.update_one(
        {"_id": ObjectId(payload['id'])},
        {"$set": {"total_score": int(total_score)}}
    )
    return jsonify({"ok": True, "total_score": int(total_score)}), 200

@app.route('/api/password/check', methods=['POST'])
def check_password():
    """Check password strength and breach status"""
    import hashlib
    import requests as http_requests
    
    data = request.get_json() or {}
    password = data.get('password', '')
    
    if not password:
        return jsonify({"error": "Password is required"}), 400
    
    # --- HIBP Pwned Passwords (k-anonymity) ---
    sha1_hash = hashlib.sha1(password.encode('utf-8')).hexdigest().upper()
    prefix, suffix = sha1_hash[:5], sha1_hash[5:]
    
    breach_count = 0
    try:
        resp = http_requests.get(
            f'https://api.pwnedpasswords.com/range/{prefix}',
            headers={'User-Agent': 'CyberShield360-PasswordChecker'},
            timeout=5,
        )
        if resp.status_code == 200:
            for line in resp.text.splitlines():
                h, count = line.split(':')
                if h.strip() == suffix:
                    breach_count = int(count.strip())
                    break
    except Exception:
        pass  # API unavailable — continue with strength check
    
    # --- Password Strength Analysis ---
    length = len(password)
    has_lower = any(c.islower() for c in password)
    has_upper = any(c.isupper() for c in password)
    has_digit = any(c.isdigit() for c in password)
    has_special = any(not c.isalnum() for c in password)
    
    pool_size = 0
    if has_lower: pool_size += 26
    if has_upper: pool_size += 26
    if has_digit: pool_size += 10
    if has_special: pool_size += 32
    
    # Score 0-4
    score = 0
    if length >= 8: score += 1
    if length >= 12: score += 1
    if has_upper and has_lower: score += 1
    if has_digit and has_special: score += 1
    
    strength_labels = ['Very Weak', 'Weak', 'Medium', 'Strong', 'Very Strong']
    
    # --- Crack Time Estimates ---
    combinations = pool_size ** length if pool_size > 0 else 1
    
    # Guesses per second for different scenarios
    attack_speeds = {
        'online_throttled': 10,
        'online_unthrottled': 1000,
        'offline_slow_hash': 10_000,
        'offline_fast_hash': 10_000_000_000,
    }
    
    def seconds_to_human(seconds):
        if seconds < 1:
            return 'instant'
        units = [
            (60, 'second'), (60, 'minute'), (24, 'hour'),
            (365, 'day'), (100, 'year'), (10, 'century'),
        ]
        val = seconds
        for divisor, name in units:
            if val < divisor:
                val = int(val)
                return f"{val:,} {name}{'s' if val != 1 else ''}"
            val /= divisor
        return f"{int(val):,} millennia"
    
    crack_times = {}
    for scenario, speed in attack_speeds.items():
        crack_times[scenario] = seconds_to_human(combinations / speed)
    
    # --- Feedback ---
    feedback = []
    if length < 8:
        feedback.append('Use at least 8 characters.')
    if length < 12:
        feedback.append('Consider using 12+ characters for better security.')
    if not has_upper:
        feedback.append('Add uppercase letters.')
    if not has_lower:
        feedback.append('Add lowercase letters.')
    if not has_digit:
        feedback.append('Add numbers.')
    if not has_special:
        feedback.append('Add special characters (!@#$%^&*).')
    if breach_count > 0:
        feedback.append(f'This password appeared in {breach_count:,} data breaches. Choose a different one!')
    if not feedback:
        feedback.append('Great password! No obvious weaknesses found.')
    
    return jsonify({
        'strength': strength_labels[score],
        'score': score,
        'breach_count': breach_count,
        'crack_times': crack_times,
        'feedback': feedback,
        'details': {
            'length': length,
            'has_uppercase': has_upper,
            'has_lowercase': has_lower,
            'has_digits': has_digit,
            'has_special': has_special,
            'character_pool': pool_size,
        }
    }), 200

# ========== WEBSITE RISK DETECTOR ==========

# Built-in suspicious keyword / TLD list
SUSPICIOUS_KEYWORDS = [
    "free-iphone", "win-prize", "claim-reward", "verify-account", "suspended",
    "confirm-identity", "limited-offer", "login-secure", "update-billing",
    "paypa1", "arnazon", "g00gle", "micros0ft", "apple-id-locked",
    "account-verify", "bank-alert", "crypto-giveaway", "nft-airdrop",
]
SUSPICIOUS_TLDS = [".tk", ".ml", ".ga", ".cf", ".gq", ".xyz", ".top", ".click", ".loan", ".work", ".party"]

KNOWN_SCAM_SITES = [
    "phishing.example.com",
    "free-iphone-winner.tk",
    "paypal-secure-login.com",
    "amazon-gift-claim.xyz",
]

def _get_domain(url: str) -> str:
    try:
        from urllib.parse import urlparse
        parsed = urlparse(url if url.startswith("http") else "https://" + url)
        return parsed.netloc.lower().lstrip("www.")
    except Exception:
        return url.lower()

def _check_ssl(url: str):
    import socket, ssl as ssl_lib
    try:
        domain = _get_domain(url)
        ctx = ssl_lib.create_default_context()
        conn = ctx.wrap_socket(socket.create_connection((domain, 443), timeout=6), server_hostname=domain)
        cert = conn.getpeercert()
        conn.close()
        expire_str = cert.get("notAfter", "")
        from datetime import datetime
        expire_date = datetime.strptime(expire_str, "%b %d %H:%M:%S %Y %Z") if expire_str else None
        days_left = (expire_date - datetime.utcnow()).days if expire_date else None
        return {"valid": True, "expires_in_days": days_left, "issuer": dict(x[0] for x in cert.get("issuer", []))}
    except ssl_lib.SSLCertVerificationError:
        return {"valid": False, "error": "Certificate verification failed"}
    except Exception as e:
        return {"valid": False, "error": str(e)}

def _check_domain_age(domain: str):
    try:
        import whois as python_whois
        w = python_whois.whois(domain)
        creation = w.creation_date
        if isinstance(creation, list):
            creation = creation[0]
        if creation:
            from datetime import datetime
            days_old = (datetime.utcnow() - creation.replace(tzinfo=None)).days
            return {"registered": True, "days_old": days_old, "created_at": str(creation)[:10]}
        return {"registered": True, "days_old": None}
    except Exception as e:
        return {"registered": False, "error": str(e)}

def _check_urlhaus(url: str):
    try:
        resp = http_requests_global.post(
            "https://urlhaus-api.abuse.ch/v1/url/",
            data={"url": url},
            timeout=6,
        )
        if resp.status_code == 200:
            data = resp.json()
            if data.get("query_status") == "is_listed":
                return {"listed": True, "threat": data.get("threat", "malware"), "source": "URLhaus (abuse.ch)"}
            return {"listed": False}
    except Exception:
        pass
    return {"listed": False, "error": "Unavailable"}

def _check_local_list(url: str, domain: str):
    # Check community reports
    if db is not None:
        col = db['community_scam_reports']
        hit = col.find_one({"$or": [{"url": url}, {"domain": domain}]})
        if hit:
            return {"listed": True, "source": "community", "reported_by": hit.get("reported_count", 1)}
    # Built-in list
    if domain in KNOWN_SCAM_SITES or url in KNOWN_SCAM_SITES:
        return {"listed": True, "source": "builtin"}
    return {"listed": False}

def _heuristic_score(url: str, domain: str, ssl_info: dict, domain_age: dict) -> dict:
    flags = []
    risk_score = 0

    if not url.startswith("https://"):
        flags.append("Uses insecure HTTP (no HTTPS)")
        risk_score += 20

    if not ssl_info.get("valid"):
        flags.append("Invalid or missing SSL certificate")
        risk_score += 25

    if ssl_info.get("expires_in_days") and ssl_info["expires_in_days"] < 7:
        flags.append(f"SSL expires in {ssl_info['expires_in_days']} days")
        risk_score += 10

    if domain_age.get("days_old") is not None and domain_age["days_old"] < 30:
        flags.append(f"Domain is only {domain_age['days_old']} days old — very new")
        risk_score += 30
    elif domain_age.get("days_old") is not None and domain_age["days_old"] < 180:
        flags.append(f"Domain is relatively new ({domain_age['days_old']} days old)")
        risk_score += 10

    for kw in SUSPICIOUS_KEYWORDS:
        if kw in domain or kw in url.lower():
            flags.append(f"Suspicious keyword detected: '{kw}'")
            risk_score += 25
            break

    for tld in SUSPICIOUS_TLDS:
        if domain.endswith(tld):
            flags.append(f"High-risk TLD: '{tld}'")
            risk_score += 20
            break

    if "login" in domain and domain.count("-") >= 2:
        flags.append("Domain structure mimics login page (phishing pattern)")
        risk_score += 20

    risk_score = min(risk_score, 100)
    if risk_score >= 70:
        verdict = "Dangerous"
    elif risk_score >= 40:
        verdict = "Suspicious"
    elif risk_score >= 15:
        verdict = "Caution"
    else:
        verdict = "Likely Safe"

    return {"risk_score": risk_score, "verdict": verdict, "flags": flags}

# Module-level import so avoid re-importing per request
try:
    import requests as http_requests_global
except ImportError:
    http_requests_global = None


@app.route('/api/website/check', methods=['POST'])
def check_website():
    """Full risk analysis for a URL"""
    data = request.get_json() or {}
    url = (data.get('url') or '').strip()
    if not url:
        return jsonify({"error": "URL is required"}), 400

    if not url.startswith("http"):
        url_for_check = "https://" + url
    else:
        url_for_check = url

    domain = _get_domain(url_for_check)

    ssl_info = _check_ssl(url_for_check)
    domain_age = _check_domain_age(domain)
    urlhaus = _check_urlhaus(url_for_check)
    local = _check_local_list(url_for_check, domain)
    heuristics = _heuristic_score(url_for_check, domain, ssl_info, domain_age)

    # Boost score if listed in threat feeds
    if urlhaus.get("listed") or local.get("listed"):
        heuristics["risk_score"] = min(heuristics["risk_score"] + 50, 100)
        heuristics["verdict"] = "Dangerous"
        if urlhaus.get("listed"):
            heuristics["flags"].insert(0, f"Listed in URLhaus threat feed ({urlhaus.get('threat', 'threat')})")
        if local.get("listed"):
            heuristics["flags"].insert(0, f"Reported as scam by {'community' if local.get('source') == 'community' else 'CyberShield database'}")

    return jsonify({
        "url": url_for_check,
        "domain": domain,
        "ssl": ssl_info,
        "domain_age": domain_age,
        "threat_feeds": {
            "urlhaus": urlhaus,
            "local": local,
        },
        "risk_score": heuristics["risk_score"],
        "verdict": heuristics["verdict"],
        "flags": heuristics["flags"],
    }), 200


# ========== COMMUNITY SCAM REPORTS ==========

@app.route('/api/community/report', methods=['POST'])
def community_report():
    """Submit a community-reported scam website"""
    data = request.get_json() or {}
    url = (data.get('url') or '').strip().lower()
    reason = (data.get('reason') or '').strip()
    reporter = (data.get('reporter') or 'anonymous').strip()

    if not url:
        return jsonify({"error": "URL is required"}), 400

    domain = _get_domain(url)
    col = db['community_scam_reports'] if db is not None else None

    if col is None:
        return jsonify({"error": "Database unavailable"}), 503

    existing = col.find_one({"domain": domain})
    if existing:
        col.update_one({"domain": domain}, {
            "$inc": {"reported_count": 1},
            "$push": {"reports": {"reporter": reporter, "reason": reason, "at": utc_now().isoformat()}}
        })
        return jsonify({"ok": True, "message": "Thank you — report added to existing entry.", "domain": domain}), 200

    col.insert_one({
        "url": url,
        "domain": domain,
        "reason": reason,
        "reporter": reporter,
        "reported_count": 1,
        "reports": [{"reporter": reporter, "reason": reason, "at": utc_now().isoformat()}],
        "created_at": utc_now(),
    })
    return jsonify({"ok": True, "message": "Scam site reported successfully.", "domain": domain}), 201


@app.route('/api/community/list', methods=['GET'])
def community_list():
    """Get all community-reported scam sites"""
    col = db['community_scam_reports'] if db is not None else None
    if col is None:
        return jsonify([]), 200
    sites = list(col.find({}, {"_id": 0, "url": 1, "domain": 1, "reason": 1, "reported_count": 1, "created_at": 1})
                 .sort("reported_count", -1).limit(100))
    for s in sites:
        if isinstance(s.get("created_at"), datetime):
            s["created_at"] = s["created_at"].isoformat()
    return jsonify(sites), 200


@app.route('/api/leaderboard', methods=['GET'])
def get_leaderboard():
    """Get top 20 players"""
    leaderboard = list(leaderboard_col.find().sort("score", -1).limit(20))
    for item in leaderboard:
        item['_id'] = str(item['_id'])
    return jsonify(leaderboard), 200

@app.route('/api/leaderboard/global', methods=['GET'])
def get_global_leaderboard():
    """Get top 15 users ranked by score from database"""
    ranked_users = list(
        leaderboard_col.find({}, {"username": 1, "score": 1, "_id": 0})
        .sort("score", -1)
        .limit(15)
    )

    if ranked_users:
        return jsonify([
            {
                "username": item.get("username", "Unknown"),
                "total_score": int(item.get("score", 0))
            }
            for item in ranked_users
        ]), 200

    top_users = list(
        users_col.find({}, {"username": 1, "total_score": 1, "_id": 0})
        .sort("total_score", -1)
        .limit(15)
    )
    return jsonify(top_users), 200

@app.route('/api/match/history', methods=['GET'])
def match_history():
    """Get user's match history"""
    token = request.headers.get('Authorization', '').replace('Bearer ', '')
    payload = verify_token(token)
    if not payload:
        return jsonify({"error": "Unauthorized"}), 401
    
    matches = list(matches_col.find(
        {"$or": [{"player1_id": payload['id']}, {"player2_id": payload['id']}]}
    ).sort("created_at", -1).limit(20))
    
    for match in matches:
        match['_id'] = str(match['_id'])
        match['created_at'] = match.get('created_at').isoformat() if match.get('created_at') else None
        match['question_start_time'] = match.get('question_start_time').isoformat() if match.get('question_start_time') else None
    
    return jsonify(matches), 200

# ========== GAME STATE ==========
active_matches = {}  # {match_id: {players: {}, questions: [], current_q: 0, ...}}
waiting_players = {}  # {user_id: {timestamp: , ...}}
waiting_room_codes = {}  # {room_code: {timestamp: , username: , user_id: , sid: }}


def clear_user_waiting_state(user_id):
    waiting_players.pop(user_id, None)

    codes_to_remove = [code for code, info in waiting_room_codes.items() if info['user_id'] == user_id]
    for code in codes_to_remove:
        waiting_room_codes.pop(code, None)


def create_waiting_player(user, user_id, sid):
    return {
        'timestamp': utc_now(),
        'username': user['username'],
        'user_id': user_id,
        'sid': sid
    }


def generate_room_code(length=6):
    while True:
        code = uuid.uuid4().hex[:length].upper()
        if code not in waiting_room_codes:
            return code


def create_match(player1_data, player2_data, room_code=None):
    match_id = str(uuid.uuid4())
    questions = get_random_questions(10)

    print(f"⚔️  Match created: {player1_data['username']} vs {player2_data['username']}")

    match_data = {
        "match_id": match_id,
        "player1_id": player1_data['user_id'],
        "player1_sid": player1_data['sid'],
        "player1_name": player1_data['username'],
        "player2_id": player2_data['user_id'],
        "player2_sid": player2_data['sid'],
        "player2_name": player2_data['username'],
        "questions": questions,
        "current_question": 0,
        "player1_score": 0,
        "player2_score": 0,
        "player1_answers": [],
        "player2_answers": [],
        "status": "in_progress",
        "created_at": utc_now(),
        "question_start_time": utc_now(),
        "answered_users": set(),
        "advance_scheduled": False,
        "room_code": room_code
    }

    active_matches[match_id] = match_data

    matches_col.insert_one({
        "match_id": match_id,
        "player1_id": player1_data['user_id'],
        "player1_name": player1_data['username'],
        "player2_id": player2_data['user_id'],
        "player2_name": player2_data['username'],
        "questions": questions,
        "current_question": 0,
        "player1_score": 0,
        "player2_score": 0,
        "player1_answers": [],
        "player2_answers": [],
        "status": "in_progress",
        "created_at": utc_now(),
        "question_start_time": utc_now(),
        "room_code": room_code
    })

    socketio.emit('match_started', {
        'match_id': match_id,
        'opponent_name': player2_data['username'],
        'total_questions': len(questions),
        'room_code': room_code
    }, room=player1_data['sid'])

    socketio.emit('match_started', {
        'match_id': match_id,
        'opponent_name': player1_data['username'],
        'total_questions': len(questions),
        'room_code': room_code
    }, room=player2_data['sid'])

    send_question(match_id)
    return match_id

# ========== WEBSOCKET EVENTS ==========
@socketio.on('connect')
def handle_connect():
    """User connects to socket"""
    emit('connection_response', {'message': 'Connected to game server'})


@socketio.on('create_room_code')
def create_room_code(data):
    data = data or {}
    token = data.get('token')
    payload = verify_token(token)

    if not payload:
        emit('error', {'message': 'Invalid token'})
        return

    user_id = payload['id']
    user = users_col.find_one({"_id": ObjectId(user_id)})

    if not user:
        emit('error', {'message': 'User not found'})
        return

    clear_user_waiting_state(user_id)

    room_code = generate_room_code()
    waiting_room_codes[room_code] = create_waiting_player(user, user_id, request.sid)

    emit('room_code_created', {
        'room_code': room_code,
        'message': 'Room created. Share this code with your opponent.'
    })


@socketio.on('join_room_code')
def join_room_code(data):
    data = data or {}
    token = data.get('token')
    room_code = (data.get('room_code') or '').strip().upper()
    payload = verify_token(token)

    if not payload:
        emit('error', {'message': 'Invalid token'})
        return

    if not room_code:
        emit('error', {'message': 'Room code is required'})
        return

    user_id = payload['id']
    user = users_col.find_one({"_id": ObjectId(user_id)})

    if not user:
        emit('error', {'message': 'User not found'})
        return

    host_data = waiting_room_codes.pop(room_code, None)
    if not host_data:
        emit('error', {'message': 'Room code not found or already used'})
        return

    if host_data['user_id'] == user_id:
        waiting_room_codes[room_code] = host_data
        emit('error', {'message': 'You cannot join your own room code'})
        return

    clear_user_waiting_state(user_id)
    guest_data = create_waiting_player(user, user_id, request.sid)
    create_match(host_data, guest_data, room_code=room_code)

@socketio.on('find_match')
def find_match(data):
    """Player searches for opponent"""
    data = data or {}
    token = data.get('token')
    payload = verify_token(token)
    
    if not payload:
        emit('error', {'message': 'Invalid token'})
        return
    
    user_id = payload['id']
    user = users_col.find_one({"_id": ObjectId(user_id)})
    
    if not user:
        emit('error', {'message': 'User not found'})
        return

    clear_user_waiting_state(user_id)
    
    # Check if already in waiting
    if user_id in waiting_players:
        emit('error', {'message': 'Already waiting for match'})
        return
    
    # Store waiting player
    waiting_players[user_id] = create_waiting_player(user, user_id, request.sid)
    
    # If only 1 waiting, wait for another
    waiting_ids = list(waiting_players.keys())
    if len(waiting_ids) < 2:
        emit('waiting', {'message': 'Waiting for opponent...', 'position': len(waiting_ids)})
        return
    
    # 2+ players waiting, create match
    player1_id = waiting_ids[0]
    player2_id = waiting_ids[1]
    
    # Remove from waiting
    p1_data = waiting_players.pop(player1_id)
    p2_data = waiting_players.pop(player2_id)
    create_match(p1_data, p2_data)

def get_random_questions(count):
    """Get random questions from all types"""
    questions = list(questions_col.find().limit(count))
    for q in questions:
        q['_id'] = str(q['_id'])
    return questions

def send_question(match_id):
    """Send next question to both players"""
    match = active_matches.get(match_id)
    if not match or match['current_question'] >= len(match['questions']):
        end_match(match_id)
        return
    
    question = match['questions'][match['current_question']]
    match['question_start_time'] = utc_now()
    match['answered_users'] = set()
    match['advance_scheduled'] = False
    current_question_index = match['current_question']
    
    payload = {
        'question_number': match['current_question'] + 1,
        'total_questions': len(match['questions']),
        'question_text': question['question'],
        'type': question['type'],
        'options': question['options'],
        'time_limit': 30
    }
    socketio.emit('question', payload, room=match['player1_sid'])
    socketio.emit('question', payload, room=match['player2_sid'])

    threading.Timer(30.5, lambda: handle_question_timeout(match_id, current_question_index)).start()

def schedule_next_question(match_id):
    match = active_matches.get(match_id)
    if not match or match.get('advance_scheduled'):
        return

    match['advance_scheduled'] = True

    def advance():
        current_match = active_matches.get(match_id)
        if not current_match:
            return
        current_match['current_question'] += 1
        send_question(match_id)

    threading.Timer(1.0, advance).start()

def handle_question_timeout(match_id, question_index):
    match = active_matches.get(match_id)
    if not match or match['current_question'] != question_index:
        return

    current_q = match['questions'][question_index]

    if match['player1_id'] not in match['answered_users']:
        match['player1_score'] -= 5
        match['player1_answers'].append({
            'question_id': current_q['_id'],
            'answer': None,
            'correct': False,
            'time_taken': 30,
            'points': -5,
            'reason': 'timeout'
        })
        socketio.emit('answer_feedback', {
            'correct': False,
            'points': -5,
            'explanation': current_q['explanation'],
            'your_score': match['player1_score'],
            'opponent_score': match['player2_score']
        }, room=match['player1_sid'])

    if match['player2_id'] not in match['answered_users']:
        match['player2_score'] -= 5
        match['player2_answers'].append({
            'question_id': current_q['_id'],
            'answer': None,
            'correct': False,
            'time_taken': 30,
            'points': -5,
            'reason': 'timeout'
        })
        socketio.emit('answer_feedback', {
            'correct': False,
            'points': -5,
            'explanation': current_q['explanation'],
            'your_score': match['player2_score'],
            'opponent_score': match['player1_score']
        }, room=match['player2_sid'])

    schedule_next_question(match_id)

@socketio.on('answer')
def handle_answer(data):
    """Player submits answer"""
    data = data or {}
    match_id = data.get('match_id')
    token = data.get('token')
    answer = data.get('answer')
    
    payload = verify_token(token)
    if not payload:
        return
    
    user_id = payload['id']
    match = active_matches.get(match_id)
    
    if not match:
        emit('error', {'message': 'Match not found'})
        return

    if user_id not in [match['player1_id'], match['player2_id']]:
        emit('error', {'message': 'You are not part of this match'})
        return

    if user_id in match['answered_users']:
        emit('error', {'message': 'Answer already submitted for this question'})
        return
    
    # Determine which player
    is_player1 = user_id == match['player1_id']
    
    current_q = match['questions'][match['current_question']]
    correct = answer == current_q['correct_answer']
    
    # Calculate time taken
    time_taken = (utc_now() - match['question_start_time']).total_seconds()
    
    # Calculate score
    points = 0
    if correct:
        points = 10
        # Time bonus: -1 point per 5 seconds over
        time_penalty = max(0, int((time_taken - 5) / 5))
        points -= time_penalty
    else:
        points = -5
    
    # Update match
    if is_player1:
        match['player1_score'] += points
        match['player1_answers'].append({
            'question_id': current_q['_id'],
            'answer': answer,
            'correct': correct,
            'time_taken': time_taken,
            'points': points
        })
    else:
        match['player2_score'] += points
        match['player2_answers'].append({
            'question_id': current_q['_id'],
            'answer': answer,
            'correct': correct,
            'time_taken': time_taken,
            'points': points
        })
    
    # Emit answer feedback to player
    emit('answer_feedback', {
        'correct': correct,
        'points': points,
        'explanation': current_q['explanation'],
        'your_score': match['player1_score'] if is_player1 else match['player2_score'],
        'opponent_score': match['player2_score'] if is_player1 else match['player1_score']
    })

    match['answered_users'].add(user_id)

    if len(match['answered_users']) >= 2:
        schedule_next_question(match_id)

def end_match(match_id):
    """End match and update stats"""
    match = active_matches.pop(match_id, None)
    if not match:
        return
    
    p1_id = match['player1_id']
    p2_id = match['player2_id']
    p1_score = match['player1_score']
    p2_score = match['player2_score']
    
    winner_id = p1_id if p1_score > p2_score else (p2_id if p2_score > p1_score else None)
    
    # Update user stats
    for player_id in [p1_id, p2_id]:
        user = users_col.find_one({"_id": ObjectId(player_id)})
        if user:
            stats = user.get('stats', {'total_matches': 0, 'wins': 0, 'losses': 0, 'highest_score': 0})
            stats['total_matches'] += 1
            
            player_score = p1_score if player_id == p1_id else p2_score
            if player_id == winner_id:
                stats['wins'] += 1
            else:
                stats['losses'] += 1
            
            stats['highest_score'] = max(stats['highest_score'], player_score)
            current_total_score = resolve_total_score(user)
            updated_total_score = current_total_score + int(player_score)
            
            users_col.update_one(
                {"_id": ObjectId(player_id)},
                {"$set": {"stats": stats, "total_score": updated_total_score}}
            )
            
            # Update leaderboard
            leaderboard_col.update_one(
                {"user_id": player_id},
                {"$set": {"username": user['username'], "score": updated_total_score, "wins": stats['wins']}},
                upsert=True
            )
    
    # Emit match end to each player directly
    end_payload = {
        'player1_name': match['player1_name'],
        'player1_score': p1_score,
        'player2_name': match['player2_name'],
        'player2_score': p2_score,
        'winner_id': winner_id
    }
    socketio.emit('match_end', end_payload, room=match['player1_sid'])
    socketio.emit('match_end', end_payload, room=match['player2_sid'])

# ========== ERROR HANDLING ==========
@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Not found"}), 404

@app.errorhandler(500)
def server_error(error):
    return jsonify({"error": "Server error"}), 500

# ========== HEALTH CHECK ==========
@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({"status": "ok", "mongodb": db is not None}), 200

if __name__ == '__main__':
    port = int(os.getenv('FLASK_PORT', 5000))
    socketio.run(app, debug=os.getenv('FLASK_ENV') == 'development', port=port, host='0.0.0.0')