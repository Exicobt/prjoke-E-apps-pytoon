import eel
import mysql.connector
from mysql.connector import Error
import bcrypt
import secrets
import requests
from datetime import datetime, timedelta
import json
import os
import base64
from pathlib import Path
import time

# ==================== KONFIGURASI ====================
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',  # Sesuaikan dengan password MySQL Anda
    'database': 'py_toon_db'
}

JIKAN_API_BASE = "https://api.jikan.moe/v4"
SESSION_FILE = "session.json"
UPLOAD_FOLDER = "web/img/uploads"

# Pastikan folder upload ada
Path(UPLOAD_FOLDER).mkdir(parents=True, exist_ok=True)

# ==================== GLOBAL VARIABLES ====================
current_user = None
current_session_token = None
last_api_call = 0  # Track last API call time for rate limiting

# ==================== DATABASE CONNECTION ====================
def get_db_connection():
    """Membuat koneksi ke database MySQL"""
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        return connection
    except Error as e:
        print(f"❌ Error connecting to MySQL: {e}")
        return None

def init_database():
    """Inisialisasi database (create tables if not exists)"""
    connection = get_db_connection()
    if not connection:
        print("❌ Database connection failed!")
        return False
    
    try:
        cursor = connection.cursor()
        print("✅ Database connection successful!")
        return True
    except Error as e:
        print(f"❌ Error initializing database: {e}")
        return False
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

# ==================== API RATE LIMITING ====================
def wait_for_rate_limit():
    """Tunggu jika perlu untuk menghindari rate limit (3 req/sec)"""
    global last_api_call
    current_time = time.time()
    time_since_last_call = current_time - last_api_call
    
    # Jikan API: 3 requests per second
    min_interval = 0.4  # 400ms between requests
    
    if time_since_last_call < min_interval:
        sleep_time = min_interval - time_since_last_call
        time.sleep(sleep_time)
    
    last_api_call = time.time()

# ==================== SESSION MANAGEMENT ====================
def save_session(user_id, session_token):
    """Simpan session ke file dan database"""
    session_data = {
        'user_id': user_id,
        'session_token': session_token,
        'timestamp': datetime.now().isoformat()
    }
    
    # Simpan ke file
    try:
        with open(SESSION_FILE, 'w') as f:
            json.dump(session_data, f)
        print(f"✅ Session saved to file for user {user_id}")
    except Exception as e:
        print(f"❌ Error saving session to file: {e}")
    
    # Simpan ke database
    connection = get_db_connection()
    if connection:
        try:
            cursor = connection.cursor()
            expires_at = datetime.now() + timedelta(days=30)
            
            query = """
                INSERT INTO sessions (user_id, session_token, expires_at)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE expires_at = %s
            """
            cursor.execute(query, (user_id, session_token, expires_at, expires_at))
            connection.commit()
            print(f"✅ Session saved to database")
        except Error as e:
            print(f"❌ Error saving session: {e}")
        finally:
            cursor.close()
            connection.close()

def load_session():
    """Load session dari file"""
    global current_user, current_session_token
    
    if not os.path.exists(SESSION_FILE):
        print("ℹ️  No existing session found")
        return None
    
    try:
        with open(SESSION_FILE, 'r') as f:
            session_data = json.load(f)
        
        session_token = session_data.get('session_token')
        
        # Validasi session di database
        connection = get_db_connection()
        if connection:
            try:
                cursor = connection.cursor(dictionary=True)
                query = """
                    SELECT s.*, u.id, u.email, u.username, u.school, u.about, u.profile_picture
                    FROM sessions s
                    JOIN users u ON s.user_id = u.id
                    WHERE s.session_token = %s AND s.expires_at > NOW()
                """
                cursor.execute(query, (session_token,))
                result = cursor.fetchone()
                
                if result:
                    current_user = {
                        'id': result['id'],
                        'email': result['email'],
                        'username': result['username'],
                        'school': result['school'],
                        'about': result['about'],
                        'profile_picture': result['profile_picture']
                    }
                    current_session_token = session_token
                    print(f"✅ Session loaded for user: {current_user['username']}")
                    return current_user
                else:
                    # Session expired or invalid
                    print("⚠️  Session expired or invalid")
                    clear_session()
                    return None
            except Error as e:
                print(f"❌ Error loading session: {e}")
                return None
            finally:
                cursor.close()
                connection.close()
    except Exception as e:
        print(f"❌ Error reading session file: {e}")
        return None

def clear_session():
    """Hapus session"""
    global current_user, current_session_token
    
    if os.path.exists(SESSION_FILE):
        os.remove(SESSION_FILE)
        print("✅ Session file deleted")
    
    if current_session_token:
        connection = get_db_connection()
        if connection:
            try:
                cursor = connection.cursor()
                query = "DELETE FROM sessions WHERE session_token = %s"
                cursor.execute(query, (current_session_token,))
                connection.commit()
                print("✅ Session deleted from database")
            except Error as e:
                print(f"❌ Error clearing session: {e}")
            finally:
                cursor.close()
                connection.close()
    
    current_user = None
    current_session_token = None

# ==================== AUTHENTICATION ====================
@eel.expose
def check_auth():
    """Cek apakah user sudah login"""
    global current_user
    
    print("🔍 Checking authentication...")
    
    if current_user:
        print(f"✅ User already logged in: {current_user['username']}")
        return {
            'authenticated': True,
            'user': current_user
        }
    
    # Coba load session dari file
    user = load_session()
    if user:
        print(f"✅ Session loaded: {user['username']}")
        return {
            'authenticated': True,
            'user': user
        }
    
    print("❌ No authentication found")
    return {
        'authenticated': False,
        'user': None
    }

@eel.expose
def register_user(user_data):
    """Register user baru"""
    print(f"📝 Registering new user: {user_data.get('email')}")
    
    connection = get_db_connection()
    if not connection:
        return {'success': False, 'message': 'Database connection failed'}
    
    try:
        cursor = connection.cursor()
        
        # Cek apakah email sudah terdaftar
        cursor.execute("SELECT id FROM users WHERE email = %s", (user_data['email'],))
        if cursor.fetchone():
            print(f"⚠️  Email already registered: {user_data['email']}")
            return {'success': False, 'message': 'Email sudah terdaftar'}
        
        # Hash password
        password_hash = bcrypt.hashpw(user_data['password'].encode('utf-8'), bcrypt.gensalt())
        
        # Insert user baru
        query = """
            INSERT INTO users (email, username, password_hash, school, about)
            VALUES (%s, %s, %s, %s, %s)
        """
        values = (
            user_data['email'],
            user_data['username'],
            password_hash.decode('utf-8'),
            user_data.get('school', ''),
            user_data.get('about', '')
        )
        
        cursor.execute(query, values)
        connection.commit()
        
        print(f"✅ User registered successfully: {user_data['username']}")
        return {'success': True, 'message': 'Registrasi berhasil! Silakan login.'}
        
    except Error as e:
        print(f"❌ Error registering user: {e}")
        return {'success': False, 'message': f'Error: {str(e)}'}
    finally:
        cursor.close()
        connection.close()

@eel.expose
def login_user(email, password):
    """Login user"""
    global current_user, current_session_token
    
    print(f"🔐 Login attempt for: {email}")
    
    connection = get_db_connection()
    if not connection:
        return {'success': False, 'message': 'Database connection failed'}
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # Cari user berdasarkan email
        query = "SELECT * FROM users WHERE email = %s"
        cursor.execute(query, (email,))
        user = cursor.fetchone()
        
        if not user:
            print(f"⚠️  User not found: {email}")
            return {'success': False, 'message': 'Email atau password salah'}
        
        # Verifikasi password
        if bcrypt.checkpw(password.encode('utf-8'), user['password_hash'].encode('utf-8')):
            # Generate session token
            session_token = secrets.token_urlsafe(32)
            
            # Set current user
            current_user = {
                'id': user['id'],
                'email': user['email'],
                'username': user['username'],
                'school': user['school'],
                'about': user['about'],
                'profile_picture': user['profile_picture']
            }
            current_session_token = session_token
            
            # Save session
            save_session(user['id'], session_token)
            
            print(f"✅ Login successful: {user['username']}")
            return {
                'success': True,
                'message': 'Login berhasil!',
                'user': current_user
            }
        else:
            print(f"⚠️  Invalid password for: {email}")
            return {'success': False, 'message': 'Email atau password salah'}
            
    except Error as e:
        print(f"❌ Error logging in: {e}")
        return {'success': False, 'message': f'Error: {str(e)}'}
    finally:
        cursor.close()
        connection.close()

@eel.expose
def logout_user():
    """Logout user"""
    print("👋 Logging out user...")
    clear_session()
    return {'success': True, 'message': 'Logout berhasil'}

# ==================== JIKAN API FUNCTIONS ====================
@eel.expose
def search_manga_jikan(query):
    """Cari manga dari Jikan API"""
    print(f"🔍 Searching manga: {query}")
    
    try:
        wait_for_rate_limit()
        
        url = f"{JIKAN_API_BASE}/manga"
        params = {'q': query, 'limit': 10}
        
        print(f"   📡 Calling API: {url}")
        print(f"   Parameters: {params}")
        
        response = requests.get(url, params=params, timeout=15)
        
        print(f"   Response status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            manga_list = data.get('data', [])
            print(f"   ✅ Found {len(manga_list)} manga")
            return manga_list
        elif response.status_code == 429:
            print(f"   ⚠️  Rate limit exceeded! Waiting...")
            time.sleep(2)
            return []
        else:
            print(f"   ❌ API Error: {response.status_code}")
            print(f"   Response: {response.text[:200]}")
            return []
    except requests.exceptions.Timeout:
        print(f"   ❌ Request timeout!")
        return []
    except Exception as e:
        print(f"   ❌ Error searching manga: {e}")
        return []

@eel.expose
def get_top_manga_jikan():
    """Ambil top manga dari Jikan API"""
    print(f"📊 Getting top manga...")
    
    try:
        wait_for_rate_limit()
        
        url = f"{JIKAN_API_BASE}/top/manga"
        params = {'limit': 20}
        
        print(f"   📡 Calling API: {url}")
        
        response = requests.get(url, params=params, timeout=15)
        
        print(f"   Response status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            manga_list = data.get('data', [])
            print(f"   ✅ Found {len(manga_list)} top manga")
            return manga_list
        elif response.status_code == 429:
            print(f"   ⚠️  Rate limit exceeded! Waiting...")
            time.sleep(2)
            return []
        else:
            print(f"   ❌ API Error: {response.status_code}")
            return []
    except requests.exceptions.Timeout:
        print(f"   ❌ Request timeout!")
        return []
    except Exception as e:
        print(f"   ❌ Error getting top manga: {e}")
        return []

@eel.expose
def get_manga_from_jikan(manga_id):
    """Ambil detail manga dari Jikan API"""
    print(f"📖 Getting manga details for ID: {manga_id}")
    
    try:
        wait_for_rate_limit()
        
        url = f"{JIKAN_API_BASE}/manga/{manga_id}"
        
        print(f"   📡 Calling API: {url}")
        
        response = requests.get(url, timeout=15)
        
        print(f"   Response status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            manga = data.get('data', None)
            if manga:
                print(f"   ✅ Manga found: {manga.get('title')}")
            return manga
        elif response.status_code == 429:
            print(f"   ⚠️  Rate limit exceeded! Waiting...")
            time.sleep(2)
            return None
        else:
            print(f"   ❌ API Error: {response.status_code}")
            return None
    except requests.exceptions.Timeout:
        print(f"   ❌ Request timeout!")
        return None
    except Exception as e:
        print(f"   ❌ Error getting manga details: {e}")
        return None

# ==================== RATING FUNCTIONS ====================
@eel.expose
def submit_rating(manga_id, score, review):
    """Submit rating untuk manga"""
    global current_user
    
    print(f"⭐ Submitting rating for manga ID: {manga_id}")
    
    if not current_user:
        return {'success': False, 'message': 'Anda harus login terlebih dahulu'}
    
    connection = get_db_connection()
    if not connection:
        return {'success': False, 'message': 'Database connection failed'}
    
    try:
        cursor = connection.cursor()
        
        # Cek apakah user sudah pernah rating manga ini
        check_query = "SELECT id FROM ratings WHERE user_id = %s AND manga_id = %s"
        cursor.execute(check_query, (current_user['id'], manga_id))
        existing_rating = cursor.fetchone()
        
        if existing_rating:
            print(f"   ⚠️  User already rated this manga")
            return {'success': False, 'message': 'Anda sudah memberikan rating untuk komik ini'}
        
        # Ambil detail manga dari API
        manga_details = get_manga_from_jikan(manga_id)
        if not manga_details:
            return {'success': False, 'message': 'Gagal mengambil detail komik'}
        
        # Insert rating
        query = """
            INSERT INTO ratings (user_id, manga_id, manga_title, manga_image, manga_synopsis, score, review)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        values = (
            current_user['id'],
            manga_id,
            manga_details['title'],
            manga_details['images']['jpg']['large_image_url'],
            manga_details.get('synopsis', ''),
            score,
            review
        )
        cursor.execute(query, values)
        
        # Update atau insert ke read_history
        history_query = """
            INSERT INTO read_history (user_id, manga_id, manga_title, manga_image, manga_synopsis, score)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE score = %s, last_read = NOW()
        """
        history_values = (
            current_user['id'],
            manga_id,
            manga_details['title'],
            manga_details['images']['jpg']['large_image_url'],
            manga_details.get('synopsis', ''),
            score,
            score
        )
        cursor.execute(history_query, history_values)
        
        connection.commit()
        
        print(f"   ✅ Rating submitted successfully")
        return {'success': True, 'message': 'Rating berhasil disimpan!'}
        
    except Error as e:
        print(f"   ❌ Error submitting rating: {e}")
        return {'success': False, 'message': f'Error: {str(e)}'}
    finally:
        cursor.close()
        connection.close()

@eel.expose
def get_read_history():
    """Ambil riwayat baca user"""
    global current_user
    
    print(f"📚 Getting read history...")
    
    if not current_user:
        return []
    
    connection = get_db_connection()
    if not connection:
        return []
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        query = """
            SELECT manga_id as mal_id, manga_title as title, manga_image as image_url, 
                   manga_synopsis as synopsis, score, last_read
            FROM read_history
            WHERE user_id = %s
            ORDER BY last_read DESC
        """
        cursor.execute(query, (current_user['id'],))
        results = cursor.fetchall()
        
        print(f"   ✅ Found {len(results)} history items")
        return results
        
    except Error as e:
        print(f"   ❌ Error getting read history: {e}")
        return []
    finally:
        cursor.close()
        connection.close()

# ==================== FAVORITE FUNCTIONS ====================
@eel.expose
def toggle_favorite(manga_id):
    """Toggle favorite manga"""
    global current_user
    
    print(f"❤️  Toggling favorite for manga ID: {manga_id}")
    
    if not current_user:
        return {'success': False, 'message': 'Anda harus login terlebih dahulu'}
    
    connection = get_db_connection()
    if not connection:
        return {'success': False, 'message': 'Database connection failed'}
    
    try:
        cursor = connection.cursor()
        
        # Cek apakah sudah ada di favorit
        check_query = "SELECT id FROM favorites WHERE user_id = %s AND manga_id = %s"
        cursor.execute(check_query, (current_user['id'], manga_id))
        existing = cursor.fetchone()
        
        if existing:
            # Hapus dari favorit
            delete_query = "DELETE FROM favorites WHERE user_id = %s AND manga_id = %s"
            cursor.execute(delete_query, (current_user['id'], manga_id))
            connection.commit()
            print(f"   ✅ Removed from favorites")
            return {'success': True, 'message': 'Dihapus dari favorit', 'action': 'removed'}
        else:
            # Tambah ke favorit
            manga_details = get_manga_from_jikan(manga_id)
            if not manga_details:
                return {'success': False, 'message': 'Gagal mengambil detail komik'}
            
            insert_query = """
                INSERT INTO favorites (user_id, manga_id, manga_title, manga_image, manga_synopsis, score)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            values = (
                current_user['id'],
                manga_id,
                manga_details['title'],
                manga_details['images']['jpg']['large_image_url'],
                manga_details.get('synopsis', ''),
                manga_details.get('score')
            )
            cursor.execute(insert_query, values)
            connection.commit()
            print(f"   ✅ Added to favorites")
            return {'success': True, 'message': 'Ditambahkan ke favorit', 'action': 'added'}
        
    except Error as e:
        print(f"   ❌ Error toggling favorite: {e}")
        return {'success': False, 'message': f'Error: {str(e)}'}
    finally:
        cursor.close()
        connection.close()

@eel.expose
def check_favorite_status(manga_id):
    """Cek apakah manga sudah di favorit"""
    global current_user
    
    if not current_user:
        return {'is_favorite': False}
    
    connection = get_db_connection()
    if not connection:
        return {'is_favorite': False}
    
    try:
        cursor = connection.cursor()
        
        query = "SELECT id FROM favorites WHERE user_id = %s AND manga_id = %s"
        cursor.execute(query, (current_user['id'], manga_id))
        result = cursor.fetchone()
        
        is_fav = result is not None
        print(f"   Favorite status for manga {manga_id}: {is_fav}")
        return {'is_favorite': is_fav}
        
    except Error as e:
        print(f"   ❌ Error checking favorite: {e}")
        return {'is_favorite': False}
    finally:
        cursor.close()
        connection.close()

@eel.expose
def get_user_favorites():
    """Ambil daftar favorit user"""
    global current_user
    
    print(f"💖 Getting user favorites...")
    
    if not current_user:
        return []
    
    connection = get_db_connection()
    if not connection:
        return []
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        query = """
            SELECT manga_id as mal_id, manga_title as title, manga_image as image_url,
                   manga_synopsis as synopsis, score, created_at
            FROM favorites
            WHERE user_id = %s
            ORDER BY created_at DESC
        """
        cursor.execute(query, (current_user['id'],))
        results = cursor.fetchall()
        
        print(f"   ✅ Found {len(results)} favorites")
        return results
        
    except Error as e:
        print(f"   ❌ Error getting favorites: {e}")
        return []
    finally:
        cursor.close()
        connection.close()

# ==================== PROFILE FUNCTIONS ====================
@eel.expose
def get_user_profile():
    """Ambil data profil user"""
    global current_user
    
    if not current_user:
        return None
    
    return current_user

@eel.expose
def upload_profile_picture(image_data):
    """Upload foto profil (base64)"""
    global current_user
    
    print(f"📸 Uploading profile picture...")
    
    if not current_user:
        return {'success': False, 'message': 'Anda harus login terlebih dahulu'}
    
    try:
        # Decode base64
        image_bytes = base64.b64decode(image_data.split(',')[1])
        
        # Generate filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"profile_{current_user['id']}_{timestamp}.jpg"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        
        # Save file
        with open(filepath, 'wb') as f:
            f.write(image_bytes)
        
        print(f"   ✅ File saved: {filepath}")
        
        # Update database
        connection = get_db_connection()
        if not connection:
            return {'success': False, 'message': 'Database connection failed'}
        
        cursor = connection.cursor()
        relative_path = f"img/uploads/{filename}"
        
        query = "UPDATE users SET profile_picture = %s WHERE id = %s"
        cursor.execute(query, (relative_path, current_user['id']))
        connection.commit()
        
        # Update current_user
        current_user['profile_picture'] = relative_path
        
        cursor.close()
        connection.close()
        
        print(f"   ✅ Profile picture updated in database")
        return {'success': True, 'message': 'Foto profil berhasil diupload', 'path': relative_path}
        
    except Exception as e:
        print(f"   ❌ Error uploading profile picture: {e}")
        return {'success': False, 'message': f'Error: {str(e)}'}

# ==================== MAIN ====================
if __name__ == '__main__':
    print("\n" + "=" * 60)
    print("🚀 STARTING PY-TOON APPLICATION")
    print("=" * 60 + "\n")
    
    # Initialize database
    print("1. Initializing database...")
    init_database()
    
    # Load existing session
    print("\n2. Checking for existing session...")
    load_session()
    
    # Initialize Eel
    print("\n3. Initializing Eel...")
    eel.init("web")
    
    # Determine start page
    start_page = "index.html" if current_user else "login.html"
    print(f"\n4. Starting application on: {start_page}")
    
    if current_user:
        print(f"   👤 Logged in as: {current_user['username']}")
    else:
        print(f"   🔓 No user logged in")
    
    print("\n" + "=" * 60)
    print("✅ APPLICATION STARTED")
    print("=" * 60 + "\n")
    
    # Start application
    eel.start(start_page, size=(1280, 720))