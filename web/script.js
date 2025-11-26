// Global variables
let currentUser = null;

// Menjalankan kode setelah semua HTML dimuat
document.addEventListener('DOMContentLoaded', async () => {
    // Check authentication first
    await checkAuthentication();
    
    // Setup Modal Search
    setupSearchModal();

    // Cek kita sedang di halaman mana, lalu jalankan fungsi yang sesuai
    const homepageGrid = document.getElementById('homepage-grid');
    const riwayatGrid = document.getElementById('riwayat-grid');
    const favoritGrid = document.getElementById('favorit-grid');
    const ratingContainer = document.getElementById('rating-container');
    const profileGrid = document.getElementById('profile-favorites-grid');

    if (homepageGrid) await fetchHomepageData(homepageGrid);
    if (riwayatGrid) await fetchRiwayatData(riwayatGrid);
    if (favoritGrid) await fetchFavoritData(favoritGrid);
    if (ratingContainer) await setupRatingPage(ratingContainer);
    if (profileGrid) await fetchProfileFavorites(profileGrid);
    
    // Setup forms
    setupLoginForm();
    setupRegisterForm();
});

// ==================================================
// AUTHENTICATION FUNCTIONS
// ==================================================

async function checkAuthentication() {
    try {
        const auth = await eel.check_auth()();
        if (auth.authenticated) {
            currentUser = auth.user;
            updateUIForLoggedInUser();
        } else {
            redirectToLoginIfNeeded();
        }
    } catch (error) {
        console.error('Error checking authentication:', error);
        redirectToLoginIfNeeded();
    }
}

function updateUIForLoggedInUser() {
    // Update user profile in navbar
    const userProfileElements = document.querySelectorAll('.user-profile span');
    userProfileElements.forEach(element => {
        element.textContent = currentUser.username;
    });
    
    // Update profile picture
    const profilePictures = document.querySelectorAll('.user-profile img');
    profilePictures.forEach(img => {
        if (currentUser.profile_picture) {
            img.src = currentUser.profile_picture;
        }
    });
    
    // Update profile page if on profile page
    if (window.location.pathname.includes('profile.html')) {
        document.querySelector('.profile-img-large').src = currentUser.profile_picture;
        document.querySelector('.profile-info h1').textContent = currentUser.username;
        document.querySelector('.subtitle').textContent = currentUser.school || 'Belum diisi';
        const aboutText = document.querySelector('.about-text p');
        if (aboutText) {
            aboutText.textContent = currentUser.about || 'Belum ada deskripsi';
        }
    }
}

function redirectToLoginIfNeeded() {
    // Pages that require authentication
    const protectedPages = ['riwayat.html', 'favorit.html', 'profile.html', 'rate.html'];
    const currentPage = window.location.pathname.split('/').pop();
    
    if (protectedPages.includes(currentPage) && !currentUser) {
        window.location.href = 'login.html';
    }
}

// Login form handler
function setupLoginForm() {
    const loginForm = document.getElementById('login-form');
    if (loginForm) {
        loginForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const email = document.getElementById('email').value;
            const password = document.getElementById('password').value;
            
            const submitBtn = loginForm.querySelector('button[type="submit"]');
            const originalText = submitBtn.textContent;
            submitBtn.textContent = 'Memproses...';
            submitBtn.disabled = true;
            
            try {
                const result = await eel.login_user(email, password)();
                if (result.success) {
                    currentUser = result.user;
                    window.location.href = 'index.html';
                } else {
                    alert(result.message);
                    submitBtn.textContent = originalText;
                    submitBtn.disabled = false;
                }
            } catch (error) {
                console.error('Login error:', error);
                alert('Terjadi kesalahan saat login');
                submitBtn.textContent = originalText;
                submitBtn.disabled = false;
            }
        });
    }
}

// Register form handler
function setupRegisterForm() {
    const registerForm = document.getElementById('register-form');
    if (registerForm) {
        registerForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const userData = {
                email: document.getElementById('email').value,
                username: document.getElementById('username').value,
                password: document.getElementById('password').value,
                school: document.getElementById('school').value,
                about: document.getElementById('about').value
            };
            
            const submitBtn = registerForm.querySelector('button[type="submit"]');
            const originalText = submitBtn.textContent;
            submitBtn.textContent = 'Memproses...';
            submitBtn.disabled = true;
            
            try {
                const result = await eel.register_user(userData)();
                alert(result.message);
                if (result.success) {
                    window.location.href = 'login.html';
                } else {
                    submitBtn.textContent = originalText;
                    submitBtn.disabled = false;
                }
            } catch (error) {
                console.error('Register error:', error);
                alert('Terjadi kesalahan saat registrasi');
                submitBtn.textContent = originalText;
                submitBtn.disabled = false;
            }
        });
    }
}

// ==================================================
// 1. HOMEPAGE (Banner + Komik Viral)
// ==================================================

async function fetchHomepageData(gridContainer) {
    const heroBanner = document.getElementById('hero-banner');
    const heroContent = document.getElementById('hero-content');

    try {
        console.log('🔍 Fetching banner manga...');
        // Get banner manga from Python
        const bannerMangaList = await eel.search_manga_jikan('one piece')();
        console.log('Banner manga response:', bannerMangaList);
        
        if (!bannerMangaList || bannerMangaList.length === 0) {
            console.error('❌ No banner manga returned from API');
            heroContent.innerHTML = '<p style="color: white;">Gagal memuat banner</p>';
            return;
        }
        
        const onePiece = bannerMangaList[0];

        if (onePiece) {
            const bgImage = document.createElement('img');
            bgImage.src = onePiece.images.jpg.large_image_url;
            bgImage.className = 'hero-bg';
            heroBanner.prepend(bgImage);

            heroContent.innerHTML = `
                <h1>${onePiece.title}</h1>
                <h2>${onePiece.title_japanese || ''}</h2>
                <div class="hero-buttons">
                    <a href="rate.html?id=${onePiece.mal_id}" class="btn-hero nonton">Beri Rating ★</a>
                    <button class="btn-hero info" onclick="alert('Fitur info detail segera hadir!')">Info Detail</button>
                </div>
            `;
        }
    } catch (err) { 
        console.error('Error loading banner:', err);
    }

    try {
        // Get trending manga from Python
        const trendingManga = await eel.get_top_manga_jikan()();
        gridContainer.innerHTML = '';

        trendingManga.forEach(manga => {
            const card = document.createElement('div');
            card.className = 'small-manga-card';
            card.innerHTML = `
                <img src="${manga.images.jpg.large_image_url}" alt="${manga.title}">
                <div class="small-manga-card-content">
                    <h3>${manga.title}</h3>
                    <span style="font-size:0.8rem; color:#666;">⭐ ${manga.score || 'N/A'}</span>
                    <div class="card-actions">
                        <a href="rate.html?id=${manga.mal_id}" class="btn-rate">Beri Rating</a>
                        <button class="btn-favorite" onclick="toggleFavorite(${manga.mal_id})">♥</button>
                    </div>
                </div>
            `;
            gridContainer.appendChild(card);
        });
    } catch (err) {
        gridContainer.innerHTML = '<p class="loading-text" style="color:red;">Gagal memuat komik viral.</p>';
    }
}

// ==================================================
// 2. HALAMAN RATING (Formulir & Detail)
// ==================================================

async function setupRatingPage(container) {
    if (!currentUser) {
        container.innerHTML = '<p style="color: white;">Silakan login terlebih dahulu untuk memberikan rating.</p>';
        return;
    }

    const params = new URLSearchParams(window.location.search);
    const mangaId = params.get('id');

    if (!mangaId) {
        container.innerHTML = '<p style="color: white;">Komik tidak ditemukan. Silakan kembali ke Beranda.</p>';
        return;
    }

    try {
        // Get manga details from Python
        const manga = await eel.get_manga_from_jikan(mangaId)();
        
        if (!manga) {
            container.innerHTML = '<p style="color:red;">Gagal memuat detail komik.</p>';
            return;
        }

        // Check favorite status
        const favoriteStatus = await eel.check_favorite_status(mangaId)();
        
        container.innerHTML = `
            <img src="${manga.images.jpg.large_image_url}" alt="${manga.title}" class="rating-manga-img">
            <div class="rating-content">
                <div class="manga-header">
                    <h1>${manga.title}</h1>
                    <button class="favorite-btn ${favoriteStatus.is_favorite ? 'favorited' : ''}" 
                            onclick="toggleFavorite(${manga.mal_id})">
                        ${favoriteStatus.is_favorite ? '❤️ Favorit' : '🤍 Tambah Favorit'}
                    </button>
                </div>
                <div class="rating-meta">
                    <p><strong>Genre:</strong> ${manga.genres.map(g => g.name).join(', ')}</p>
                    <p><strong>Status:</strong> ${manga.status}</p>
                    <p><strong>Chapter:</strong> ${manga.chapters || 'N/A'}</p>
                    <p><strong>Rating Global:</strong> ⭐ ${manga.score || 'N/A'}</p>
                </div>
                <p style="line-height: 1.6; margin-bottom: 1.5rem;">
                    ${manga.synopsis ? manga.synopsis.substring(0, 300) + '...' : 'Tidak ada sinopsis.'}
                </p>

                <form class="rating-form" onsubmit="handleRatingSubmit(event, ${manga.mal_id})">
                    <h3>Berikan Penilaian Anda</h3>
                    
                    <div class="form-group">
                        <label>Skor (1-10)</label>
                        <select class="rating-select" id="rating-score" required>
                            <option value="" disabled selected>-</option>
                            <option value="10">10 - Masterpiece</option>
                            <option value="9">9 - Sangat Bagus</option>
                            <option value="8">8 - Bagus</option>
                            <option value="7">7 - Lumayan</option>
                            <option value="6">6 - Biasa Saja</option>
                            <option value="5">5 - Rata-rata</option>
                            <option value="4">4 - Kurang</option>
                            <option value="3">3 - Buruk</option>
                            <option value="2">2 - Sangat Buruk</option>
                            <option value="1">1 - Terrible</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label>Ulasan Singkat</label>
                        <textarea class="review-textarea" id="rating-review" placeholder="Tulis pendapat Anda tentang komik ini..."></textarea>
                    </div>

                    <button type="submit" class="submit-rating-btn">Kirim Rating</button>
                </form>
            </div>
        `;
    } catch (err) {
        container.innerHTML = '<p style="color:red;">Gagal memuat detail komik.</p>';
    }
}

async function handleRatingSubmit(e, mangaId) {
    e.preventDefault();
    
    const score = document.getElementById('rating-score').value;
    const review = document.getElementById('rating-review').value;
    
    const submitBtn = e.target.querySelector('button[type="submit"]');
    const originalText = submitBtn.textContent;
    submitBtn.textContent = 'Mengirim...';
    submitBtn.disabled = true;

    try {
        const result = await eel.submit_rating(mangaId, parseInt(score), review)();
        alert(result.message);
        if (result.success) {
            window.location.href = 'riwayat.html';
        } else {
            submitBtn.textContent = originalText;
            submitBtn.disabled = false;
        }
    } catch (err) {
        console.error('Error submitting rating:', err);
        alert('Gagal mengirim rating.');
        submitBtn.textContent = originalText;
        submitBtn.disabled = false;
    }
}

// ==================================================
// 3. FUNGSI FETCH DATA STANDAR (Riwayat, Favorit, Profil)
// ==================================================

// Halaman Riwayat (From Database)
async function fetchRiwayatData(container) {
    if (!currentUser) {
        container.innerHTML = '<p>Silakan login untuk melihat riwayat.</p>';
        return;
    }

    try {
        const history = await eel.get_read_history()();
        displayMangaGrid(container, history, 'riwayat');
    } catch (err) {
        console.error('Error fetching history:', err);
        container.innerHTML = '<p style="color:red;">Gagal memuat riwayat.</p>';
    }
}

// Halaman Favorit (From Database)
async function fetchFavoritData(container) {
    if (!currentUser) {
        container.innerHTML = '<p>Silakan login untuk melihat favorit.</p>';
        return;
    }

    try {
        const favorites = await eel.get_user_favorites()();
        displayMangaGrid(container, favorites, 'favorit');
    } catch (err) {
        console.error('Error fetching favorites:', err);
        container.innerHTML = '<p style="color:red;">Gagal memuat favorit.</p>';
    }
}

// Halaman Profil (From Database)
async function fetchProfileFavorites(container) {
    if (!currentUser) {
        container.innerHTML = '<p>Silakan login untuk melihat profil.</p>';
        return;
    }

    try {
        const favorites = await eel.get_user_favorites()();
        const limitedFavorites = favorites.slice(0, 4);
        displayMangaGrid(container, limitedFavorites, 'profile');
    } catch (err) {
        console.error('Error fetching profile favorites:', err);
        container.innerHTML = '<p style="color:red;">Gagal memuat favorit.</p>';
    }
}

// Helper function to display manga grid
function displayMangaGrid(container, mangaList, type = 'default') {
    if (!mangaList || mangaList.length === 0) {
        let message = 'Tidak ada data.';
        if (type === 'favorit') message = 'Belum ada komik favorit.';
        if (type === 'riwayat') message = 'Belum ada riwayat baca.';
        container.innerHTML = `<p>${message}</p>`;
        return;
    }

    container.innerHTML = '';
    mangaList.forEach(manga => {
        const cardWrapper = document.createElement('div');
        cardWrapper.className = 'manga-card-wrapper';
        
        cardWrapper.innerHTML = `
            <div class="manga-card">
                <img src="${manga.image_url || manga.images?.jpg.large_image_url}" alt="${manga.title}">
                <div class="card-content">
                    <h3>${manga.title}</h3>
                    <div class="rating">${generateStars(manga.score)}</div>
                    <strong class="review-title">Sinopsis:</strong>
                    <p class="review-text">${(manga.synopsis || '').substring(0, 150)}...</p>
                    <div class="card-actions">
                        <a href="rate.html?id=${manga.mal_id}" class="btn-rate">Beri Rating</a>
                        ${type !== 'favorit' ? `<button class="btn-favorite" onclick="toggleFavorite(${manga.mal_id})">♥</button>` : ''}
                    </div>
                </div>
            </div>
        `;
        container.appendChild(cardWrapper);
    });
}

function generateStars(score) {
    if (!score) return '<span style="color:#ccc;">N/A</span>';
    return `⭐ ${score}`;
}

// ==================================================
// 4. FAVORITE & INTERACTION FUNCTIONS
// ==================================================

async function toggleFavorite(mangaId) {
    if (!currentUser) {
        alert('Silakan login terlebih dahulu untuk menambah favorit.');
        return;
    }

    try {
        const result = await eel.toggle_favorite(mangaId)();
        alert(result.message);
        
        if (result.success) {
            // Update UI if on rating page
            const favoriteBtn = document.querySelector('.favorite-btn');
            if (favoriteBtn) {
                if (result.action === 'added') {
                    favoriteBtn.classList.add('favorited');
                    favoriteBtn.innerHTML = '❤️ Favorit';
                } else {
                    favoriteBtn.classList.remove('favorited');
                    favoriteBtn.innerHTML = '🤍 Tambah Favorit';
                }
            }
            
            // Reload if on favorites page
            if (window.location.pathname.includes('favorit.html')) {
                window.location.reload();
            }
        }
    } catch (err) {
        console.error('Error toggling favorite:', err);
        alert('Gagal mengupdate favorit.');
    }
}

// ==================================================
// 5. LOGIKA SEARCH
// ==================================================

function setupSearchModal() {
    const modal = document.getElementById('search-modal');
    if(!modal) return;

    const openBtn = document.getElementById('open-search-btn');
    const closeBtn = document.getElementById('close-search-btn');
    
    if (openBtn) openBtn.onclick = () => modal.style.display = 'flex';
    if (closeBtn) closeBtn.onclick = () => modal.style.display = 'none';
    
    modal.onclick = (e) => { 
        if(e.target === modal) modal.style.display = 'none'; 
    };

    const searchForm = document.getElementById('search-form');
    const searchInput = document.getElementById('search-input');
    
    if (searchForm && searchInput) {
        const searchBtn = searchForm.querySelector('button');

        searchForm.onsubmit = async (e) => {
            e.preventDefault();
            
            const query = searchInput.value;
            if(!query) return;

            const originalText = searchBtn.innerText;
            searchBtn.innerText = "Mencari...";
            searchBtn.disabled = true;

            try {
                const results = await eel.search_manga_jikan(query)();
                
                if (results && results.length > 0) {
                    const topManga = results[0];
                    window.location.href = `rate.html?id=${topManga.mal_id}`;
                } else {
                    alert(`Komik "${query}" tidak ditemukan!`);
                    searchBtn.innerText = originalText;
                    searchBtn.disabled = false;
                }
            } catch (error) {
                console.error("Search error:", error);
                alert("Gagal mencari komik.");
                searchBtn.innerText = originalText;
                searchBtn.disabled = false;
            }
        };
    }
}

// ==================================================
// 6. PROFILE PICTURE UPLOAD
// ==================================================

function setupProfilePictureUpload() {
    const uploadInput = document.getElementById('profile-picture-upload');
    if (uploadInput) {
        uploadInput.addEventListener('change', async (e) => {
            const file = e.target.files[0];
            if (!file) return;
            
            // Validasi file
            if (!file.type.startsWith('image/')) {
                alert('File harus berupa gambar!');
                return;
            }
            
            if (file.size > 5 * 1024 * 1024) {
                alert('Ukuran file maksimal 5MB!');
                return;
            }
            
            try {
                // Convert to base64
                const reader = new FileReader();
                reader.onload = async (event) => {
                    const base64Data = event.target.result;
                    
                    const result = await eel.upload_profile_picture(base64Data)();
                    if (result.success) {
                        alert(result.message);
                        // Update UI
                        document.querySelectorAll('.user-profile img').forEach(img => {
                            img.src = result.path;
                        });
                        document.querySelector('.profile-img-large').src = result.path;
                    } else {
                        alert(result.message);
                    }
                };
                reader.readAsDataURL(file);
            } catch (error) {
                console.error('Error uploading:', error);
                alert('Gagal mengupload foto profil');
            }
        });
    }
}

// Call this after DOM loaded if on profile page
if (window.location.pathname.includes('profile.html')) {
    document.addEventListener('DOMContentLoaded', setupProfilePictureUpload);
}