import sqlite3
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

DATABASE = 'skillswap.db'

def get_db():
    """Get database connection."""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize the database with tables."""
    conn = get_db()
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            name TEXT NOT NULL,
            bio TEXT DEFAULT '',
            credits INTEGER DEFAULT 5,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Skills table (offers and requests)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('offer', 'request')),
            description TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    
    # Messages table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_id INTEGER NOT NULL,
            receiver_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            read INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (sender_id) REFERENCES users(id),
            FOREIGN KEY (receiver_id) REFERENCES users(id)
        )
    ''')
    
    # Credit transactions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS credit_transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            reason TEXT NOT NULL,
            other_user_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (other_user_id) REFERENCES users(id)
        )
    ''')
    
    conn.commit()
    conn.close()

# User functions
def create_user(email, password, name):
    """Create a new user."""
    conn = get_db()
    cursor = conn.cursor()
    try:
        password_hash = generate_password_hash(password, method='pbkdf2:sha256')
        cursor.execute(
            'INSERT INTO users (email, password_hash, name) VALUES (?, ?, ?)',
            (email.lower(), password_hash, name)
        )
        conn.commit()
        user_id = cursor.lastrowid
        
        # Log initial credits
        cursor.execute(
            'INSERT INTO credit_transactions (user_id, amount, reason) VALUES (?, ?, ?)',
            (user_id, 5, 'Welcome bonus')
        )
        conn.commit()
        conn.close()
        return user_id
    except sqlite3.IntegrityError:
        conn.close()
        return None

def get_user_by_email(email):
    """Get user by email."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE email = ?', (email.lower(),))
    user = cursor.fetchone()
    conn.close()
    return user

def get_user_by_id(user_id):
    """Get user by ID."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))
    user = cursor.fetchone()
    conn.close()
    return user

def verify_password(user, password):
    """Verify user password."""
    return check_password_hash(user['password_hash'], password)

def update_user_profile(user_id, name, bio):
    """Update user profile."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        'UPDATE users SET name = ?, bio = ? WHERE id = ?',
        (name, bio, user_id)
    )
    conn.commit()
    conn.close()

# Skill functions
def add_skill(user_id, name, skill_type, description=''):
    """Add a skill (offer or request)."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO skills (user_id, name, type, description) VALUES (?, ?, ?, ?)',
        (user_id, name, skill_type, description)
    )
    conn.commit()
    skill_id = cursor.lastrowid
    conn.close()
    return skill_id

def get_user_skills(user_id):
    """Get all skills for a user."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM skills WHERE user_id = ? ORDER BY created_at DESC', (user_id,))
    skills = cursor.fetchall()
    conn.close()
    return skills

def delete_skill(skill_id, user_id):
    """Delete a skill."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM skills WHERE id = ? AND user_id = ?', (skill_id, user_id))
    conn.commit()
    conn.close()

def find_matches(user_id):
    """Find matching users based on skills."""
    conn = get_db()
    cursor = conn.cursor()
    
    # Get user's requests
    cursor.execute('SELECT name FROM skills WHERE user_id = ? AND type = "request"', (user_id,))
    user_requests = [row['name'].lower() for row in cursor.fetchall()]
    
    # Get user's offers
    cursor.execute('SELECT name FROM skills WHERE user_id = ? AND type = "offer"', (user_id,))
    user_offers = [row['name'].lower() for row in cursor.fetchall()]
    
    matches = []
    
    if user_requests:
        # Find users who offer what we need
        placeholders = ','.join('?' * len(user_requests))
        cursor.execute(f'''
            SELECT DISTINCT u.*, s.name as skill_name, s.type as skill_type, s.description
            FROM users u
            JOIN skills s ON u.id = s.user_id
            WHERE u.id != ? AND s.type = "offer" AND LOWER(s.name) IN ({placeholders})
        ''', [user_id] + user_requests)
        for row in cursor.fetchall():
            matches.append({
                'user': dict(row),
                'match_type': 'They can help you',
                'skill': row['skill_name']
            })
    
    if user_offers:
        # Find users who need what we offer
        placeholders = ','.join('?' * len(user_offers))
        cursor.execute(f'''
            SELECT DISTINCT u.*, s.name as skill_name, s.type as skill_type, s.description
            FROM users u
            JOIN skills s ON u.id = s.user_id
            WHERE u.id != ? AND s.type = "request" AND LOWER(s.name) IN ({placeholders})
        ''', [user_id] + user_offers)
        for row in cursor.fetchall():
            matches.append({
                'user': dict(row),
                'match_type': 'You can help them',
                'skill': row['skill_name']
            })
    
    conn.close()
    return matches

# Message functions
def send_message(sender_id, receiver_id, content):
    """Send a message."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO messages (sender_id, receiver_id, content) VALUES (?, ?, ?)',
        (sender_id, receiver_id, content)
    )
    conn.commit()
    message_id = cursor.lastrowid
    conn.close()
    return message_id

def get_conversations(user_id):
    """Get all conversations for a user."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT DISTINCT 
            CASE 
                WHEN sender_id = ? THEN receiver_id 
                ELSE sender_id 
            END as other_user_id
        FROM messages
        WHERE sender_id = ? OR receiver_id = ?
    ''', (user_id, user_id, user_id))
    
    conversations = []
    for row in cursor.fetchall():
        other_user = get_user_by_id(row['other_user_id'])
        if other_user:
            # Get last message
            cursor.execute('''
                SELECT * FROM messages 
                WHERE (sender_id = ? AND receiver_id = ?) 
                   OR (sender_id = ? AND receiver_id = ?)
                ORDER BY created_at DESC LIMIT 1
            ''', (user_id, row['other_user_id'], row['other_user_id'], user_id))
            last_msg = cursor.fetchone()
            
            # Count unread
            cursor.execute('''
                SELECT COUNT(*) as unread FROM messages 
                WHERE sender_id = ? AND receiver_id = ? AND read = 0
            ''', (row['other_user_id'], user_id))
            unread = cursor.fetchone()['unread']
            
            conversations.append({
                'user': dict(other_user),
                'last_message': dict(last_msg) if last_msg else None,
                'unread': unread
            })
    
    conn.close()
    return conversations

def get_chat_messages(user_id, other_user_id):
    """Get messages between two users."""
    conn = get_db()
    cursor = conn.cursor()
    
    # Mark messages as read
    cursor.execute('''
        UPDATE messages SET read = 1 
        WHERE sender_id = ? AND receiver_id = ?
    ''', (other_user_id, user_id))
    conn.commit()
    
    # Get messages
    cursor.execute('''
        SELECT m.*, u.name as sender_name
        FROM messages m
        JOIN users u ON m.sender_id = u.id
        WHERE (m.sender_id = ? AND m.receiver_id = ?)
           OR (m.sender_id = ? AND m.receiver_id = ?)
        ORDER BY m.created_at ASC
    ''', (user_id, other_user_id, other_user_id, user_id))
    messages = cursor.fetchall()
    conn.close()
    return messages

# Credit functions
def transfer_credit(from_user_id, to_user_id, reason):
    """Transfer 1 credit from one user to another."""
    conn = get_db()
    cursor = conn.cursor()
    
    # Check if sender has enough credits
    cursor.execute('SELECT credits FROM users WHERE id = ?', (from_user_id,))
    sender = cursor.fetchone()
    if not sender or sender['credits'] < 1:
        conn.close()
        return False
    
    # Deduct from sender
    cursor.execute('UPDATE users SET credits = credits - 1 WHERE id = ?', (from_user_id,))
    cursor.execute(
        'INSERT INTO credit_transactions (user_id, amount, reason, other_user_id) VALUES (?, ?, ?, ?)',
        (from_user_id, -1, reason, to_user_id)
    )
    
    # Add to receiver
    cursor.execute('UPDATE users SET credits = credits + 1 WHERE id = ?', (to_user_id,))
    cursor.execute(
        'INSERT INTO credit_transactions (user_id, amount, reason, other_user_id) VALUES (?, ?, ?, ?)',
        (to_user_id, 1, reason, from_user_id)
    )
    
    conn.commit()
    conn.close()
    return True

def get_credit_history(user_id):
    """Get credit transaction history."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT ct.*, u.name as other_user_name
        FROM credit_transactions ct
        LEFT JOIN users u ON ct.other_user_id = u.id
        WHERE ct.user_id = ?
        ORDER BY ct.created_at DESC
    ''', (user_id,))
    history = cursor.fetchall()
    conn.close()
    return history

# Initialize database on import
init_db()
