from pyrogram import Client, filters
import json
import os

API_ID = int(os.environ.get("TG_API_ID", "0"))
API_HASH = os.environ.get("TG_API_HASH", "")
BOT_TOKEN = os.environ.get("TG_BOT_TOKEN", "")

DB_FILE = "movies.json"
HTML_FILE = "index.html"


# Create file if not exists
if not os.path.exists(DB_FILE):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump({"movies": []}, f, indent=4)

app = Client("Mystream0_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)


def load_movies():
    with open(DB_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data["movies"] if "movies" in data else data


def remove_duplicates(movies):
    unique = {}
    for movie in movies:
        unique[movie["file_id"]] = movie
    return list(unique.values())


def format_size(size_bytes):
    gb = size_bytes / (1024 ** 3)
    if gb >= 1:
        return f"{gb:.2f} GB"
    mb = size_bytes / (1024 ** 2)
    return f"{mb:.1f} MB"


def get_category(duration_seconds):
    if duration_seconds and duration_seconds < 600:
        return "song"
    return "movie"


def generate_html(movies):
    movies = list(reversed(movies))

    cards_html = ""
    for i, movie in enumerate(movies):
        stream_url = f"http://127.0.0.1:8000/stream/{movie['file_id']}"
        title = movie.get("title", "Untitled")
        js_title = title.replace("\\", "\\\\").replace("'", "\\'")
        size_label = format_size(movie.get("file_size", 0))
        category = movie.get("category", get_category(movie.get("duration", 0)))
        ext = movie.get("file_name", "").rsplit(".", 1)[-1].upper() if "file_name" in movie else "VIDEO"
        delay = (i % 12) * 80  # stagger animation per row

        cards_html += f"""
        <div class="card" style="animation-delay:{delay}ms" data-title="{title.lower()}" data-category="{category}">
          <div class="card-glow"></div>
          <div class="thumb-wrap">
            <div class="thumb-overlay">
              <button class="play-btn" onclick="openModal('{stream_url}', '{js_title}')">
                <svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>
              </button>
            </div>
            <div class="thumb-placeholder">
              <span class="thumb-icon">🎬</span>
              <span class="ext-badge">{ext}</span>
            </div>
          </div>
          <div class="card-info">
            <h3 class="card-title" title="{title}">{title}</h3>
            <div class="card-meta">
              <div class="meta-left">
                <span class="meta-size">{size_label}</span>
                <span class="category-badge">{category.title()}</span>
              </div>
              <button class="stream-btn" onclick="openModal('{stream_url}', '{js_title}')">
                ▶ Watch
              </button>
            </div>
          </div>
        </div>"""

    total = len(movies)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>NOVA — Stream</title>
  <link rel="preconnect" href="https://fonts.googleapis.com"/>
  <link href="https://fonts.googleapis.com/css2?family=Bebas+Neue&family=DM+Sans:wght@300;400;500&display=swap" rel="stylesheet"/>
  <style>
    /* —— RESET & BASE —— */
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}

    :root {{
      --bg:        #090b10;
      --surface:   #0f1118;
      --surface2:  #161b26;
      --border:    rgba(255,255,255,0.06);
      --accent:    #e8272f;
      --accent2:   #ff6b35;
      --gold:      #f5c518;
      --text:      #e8eaf0;
      --muted:     #6b7280;
      --glow:      rgba(232,39,47,0.35);
    }}

    html {{ scroll-behavior: smooth; }}

    body {{
      background: var(--bg);
      color: var(--text);
      font-family: 'DM Sans', sans-serif;
      min-height: 100vh;
      overflow-x: hidden;
      cursor: default;
    }}

    /* —— GRAIN TEXTURE —— */
    body::before {{
      content: '';
      position: fixed; inset: 0;
      background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noise'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noise)' opacity='0.04'/%3E%3C/svg%3E");
      pointer-events: none; z-index: 9999; opacity: 0.4;
    }}

    /* —— AMBIENT ORBS —— */
    .orb {{
      position: fixed; border-radius: 50%;
      filter: blur(120px); pointer-events: none; z-index: 0;
      animation: orb-drift 20s ease-in-out infinite alternate;
    }}
    .orb-1 {{ width: 600px; height: 600px; background: rgba(232,39,47,0.08); top:-150px; left:-150px; animation-duration:18s; }}
    .orb-2 {{ width: 400px; height: 400px; background: rgba(255,107,53,0.06); bottom:0; right:-100px; animation-duration:24s; animation-delay:-8s; }}
    .orb-3 {{ width: 300px; height: 300px; background: rgba(245,197,24,0.04); top:40%; left:50%; animation-duration:30s; animation-delay:-4s; }}

    @keyframes orb-drift {{
      0%   {{ transform: translate(0,0) scale(1); }}
      100% {{ transform: translate(40px,60px) scale(1.12); }}
    }}

    /* —— HEADER —— */
    header {{
      position: sticky; top: 0; z-index: 100;
      backdrop-filter: blur(20px) saturate(180%);
      -webkit-backdrop-filter: blur(20px) saturate(180%);
      background: rgba(9,11,16,0.85);
      border-bottom: 1px solid var(--border);
      padding: 0 clamp(16px, 4vw, 48px);
      display: flex; align-items: center; justify-content: space-between;
      height: 64px;
      animation: slide-down 0.6s cubic-bezier(0.16,1,0.3,1) both;
    }}

    @keyframes slide-down {{
      from {{ transform: translateY(-100%); opacity: 0; }}
      to   {{ transform: translateY(0);     opacity: 1; }}
    }}

    .logo {{
      font-family: 'Bebas Neue', sans-serif;
      font-size: 28px; letter-spacing: 3px;
      background: linear-gradient(135deg, var(--accent), var(--accent2));
      -webkit-background-clip: text; -webkit-text-fill-color: transparent;
      background-clip: text;
      text-shadow: none;
      position: relative;
    }}
    .logo::after {{
      content: '●'; font-size: 6px;
      position: absolute; top: 6px; right: -10px;
      -webkit-text-fill-color: var(--gold);
      animation: pulse-dot 2s ease-in-out infinite;
    }}
    @keyframes pulse-dot {{
      0%,100% {{ opacity:1; transform:scale(1); }}
      50%      {{ opacity:0.4; transform:scale(1.6); }}
    }}

    .header-right {{ display: flex; align-items: center; gap: 16px; }}

    .count-badge {{
      background: var(--surface2);
      border: 1px solid var(--border);
      border-radius: 20px;
      padding: 4px 12px;
      font-size: 12px;
      color: var(--muted);
      letter-spacing: 0.5px;
    }}
    .count-badge strong {{ color: var(--accent); }}

    /* —— SEARCH —— */
    .search-wrap {{
      position: relative;
    }}
    .search-wrap svg {{
      position: absolute; left: 12px; top: 50%; transform: translateY(-50%);
      color: var(--muted); pointer-events: none;
    }}
    #search {{
      background: var(--surface2);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 14px 8px 36px;
      color: var(--text);
      font-family: 'DM Sans', sans-serif;
      font-size: 13px;
      width: 220px;
      outline: none;
      transition: border-color 0.2s, box-shadow 0.2s, width 0.3s;
    }}
    #search:focus {{
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(232,39,47,0.12);
      width: 280px;
    }}
    #search::placeholder {{ color: var(--muted); }}

    /* —— HERO STRIP —— */
    .hero {{
      position: relative; z-index: 1;
      padding: clamp(32px,5vw,64px) clamp(16px,4vw,48px) clamp(16px,3vw,32px);
      animation: fade-up 0.8s 0.2s cubic-bezier(0.16,1,0.3,1) both;
    }}
    @keyframes fade-up {{
      from {{ opacity:0; transform:translateY(32px); }}
      to   {{ opacity:1; transform:translateY(0); }}
    }}
    .hero h2 {{
      font-family: 'Bebas Neue', sans-serif;
      font-size: clamp(36px, 6vw, 72px);
      letter-spacing: 2px;
      line-height: 0.95;
    }}
    .hero h2 span {{ color: var(--accent); }}
    .hero p {{
      margin-top: 12px;
      color: var(--muted);
      font-size: 14px;
      font-weight: 300;
      letter-spacing: 0.3px;
    }}

    /* —— DIVIDER —— */
    .section-label {{
      padding: 0 clamp(16px,4vw,48px) 16px;
      display: flex; align-items: center; gap: 12px;
      font-size: 11px; letter-spacing: 2px;
      text-transform: uppercase; color: var(--muted);
      position: relative; z-index: 1;
    }}
    .section-label::after {{
      content: ''; flex: 1;
      height: 1px; background: var(--border);
    }}

    /* —— GRID —— */
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
      gap: clamp(12px, 2vw, 20px);
      padding: 0 clamp(16px,4vw,48px) clamp(48px,6vw,80px);
      position: relative; z-index: 1;
    }}

    /* —— CARD —— */
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      overflow: hidden;
      position: relative;
      cursor: pointer;
      animation: card-in 0.55s cubic-bezier(0.16,1,0.3,1) both;
      transition: transform 0.35s cubic-bezier(0.16,1,0.3,1),
                  border-color 0.25s,
                  box-shadow 0.35s;
    }}
    @keyframes card-in {{
      from {{ opacity:0; transform:translateY(24px) scale(0.96); }}
      to   {{ opacity:1; transform:translateY(0) scale(1); }}
    }}

    .card:hover {{
      transform: translateY(-6px) scale(1.02);
      border-color: rgba(232,39,47,0.3);
      box-shadow: 0 20px 60px rgba(0,0,0,0.5), 0 0 0 1px rgba(232,39,47,0.15);
    }}

    .card-glow {{
      position: absolute; inset: 0;
      background: radial-gradient(ellipse at 50% 0%, rgba(232,39,47,0.12), transparent 70%);
      opacity: 0;
      transition: opacity 0.4s;
      pointer-events: none;
    }}
    .card:hover .card-glow {{ opacity: 1; }}

    /* Thumbnail */
    .thumb-wrap {{
      position: relative;
      aspect-ratio: 16/9;
      background: var(--surface2);
      overflow: hidden;
    }}
    .thumb-placeholder {{
      width: 100%; height: 100%;
      display: flex; flex-direction: column;
      align-items: center; justify-content: center;
      gap: 8px;
      background: linear-gradient(135deg, #0f1118 0%, #161b26 100%);
    }}
    .thumb-icon {{ font-size: 32px; opacity: 0.35; }}

    .ext-badge {{
      font-family: 'DM Sans', sans-serif;
      font-size: 9px; font-weight: 500;
      letter-spacing: 1.5px;
      background: var(--accent);
      color: #fff;
      padding: 2px 7px;
      border-radius: 4px;
      opacity: 0.8;
    }}

    .thumb-overlay {{
      position: absolute; inset: 0;
      background: rgba(0,0,0,0.55);
      display: flex; align-items: center; justify-content: center;
      opacity: 0;
      transition: opacity 0.3s;
      backdrop-filter: blur(2px);
    }}
    .card:hover .thumb-overlay {{ opacity: 1; }}

    .play-btn {{
      width: 56px; height: 56px;
      border-radius: 50%;
      border: 2px solid rgba(255,255,255,0.9);
      background: rgba(232,39,47,0.85);
      color: #fff;
      cursor: pointer;
      display: flex; align-items: center; justify-content: center;
      transform: scale(0.8);
      transition: transform 0.25s cubic-bezier(0.34,1.56,0.64,1), background 0.2s;
      backdrop-filter: blur(4px);
    }}
    .play-btn svg {{ width: 22px; height: 22px; margin-left: 3px; }}
    .card:hover .play-btn {{ transform: scale(1); }}
    .play-btn:hover {{ background: var(--accent); transform: scale(1.1) !important; }}

    /* Card info */
    .card-info {{
      padding: 14px;
      background: linear-gradient(to bottom, var(--surface), var(--surface2));
    }}
    .card-title {{
      font-size: 13px; font-weight: 500;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
      margin-bottom: 10px;
      color: var(--text);
      letter-spacing: 0.2px;
    }}
    .card-meta {{
      display: flex; align-items: center; justify-content: space-between;
    }}
    .meta-left {{
      display: flex; align-items: center; gap: 8px;
    }}
    .meta-size {{
      font-size: 11px; color: var(--muted); font-weight: 300;
    }}
    .category-badge {{
      font-size: 10px;
      color: var(--text);
      background: rgba(255,255,255,0.06);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 2px 8px;
      letter-spacing: 0.4px;
      text-transform: uppercase;
    }}

    .stream-btn {{
      background: linear-gradient(135deg, var(--accent), var(--accent2));
      border: none;
      border-radius: 6px;
      color: #fff;
      font-family: 'DM Sans', sans-serif;
      font-size: 11px; font-weight: 500;
      letter-spacing: 0.5px;
      padding: 5px 12px;
      cursor: pointer;
      transition: opacity 0.2s, transform 0.2s, box-shadow 0.2s;
    }}
    .stream-btn:hover {{
      opacity: 0.9;
      transform: scale(1.05);
      box-shadow: 0 4px 16px var(--glow);
    }}

    /* —— MODAL —— */
    #modal {{
      display: none;
      position: fixed; inset: 0; z-index: 1000;
      align-items: center; justify-content: center;
      background: rgba(0,0,0,0.92);
      backdrop-filter: blur(12px);
      padding: 16px;
      animation: modal-fade 0.25s ease both;
    }}
    #modal.open {{ display: flex; }}
    @keyframes modal-fade {{
      from {{ opacity:0; }}
      to   {{ opacity:1; }}
    }}

    .modal-box {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 18px;
      width: 100%; max-width: 900px;
      overflow: hidden;
      box-shadow: 0 40px 120px rgba(0,0,0,0.8), 0 0 0 1px rgba(255,255,255,0.04);
      animation: modal-up 0.35s cubic-bezier(0.16,1,0.3,1) both;
    }}
    @keyframes modal-up {{
      from {{ transform:scale(0.92) translateY(20px); opacity:0; }}
      to   {{ transform:scale(1) translateY(0);       opacity:1; }}
    }}

    .modal-header {{
      display: flex; align-items: center; justify-content: space-between;
      padding: 18px 20px 14px;
      border-bottom: 1px solid var(--border);
    }}
    .modal-title {{
      font-size: 15px; font-weight: 500;
      max-width: calc(100% - 40px);
      overflow: hidden; white-space: nowrap; text-overflow: ellipsis;
    }}
    .modal-close {{
      background: var(--surface2);
      border: 1px solid var(--border);
      border-radius: 50%;
      color: var(--muted);
      width: 32px; height: 32px;
      cursor: pointer;
      font-size: 16px; line-height: 1;
      display: flex; align-items: center; justify-content: center;
      flex-shrink: 0;
      transition: background 0.2s, color 0.2s, transform 0.2s;
    }}
    .modal-close:hover {{
      background: var(--accent); color: #fff;
      transform: rotate(90deg);
    }}

    #modal-video {{
      width: 100%;
      aspect-ratio: 16/9;
      background: #000;
      display: block;
    }}

    /* —— EMPTY STATE —— */
    .empty {{
      grid-column: 1/-1;
      text-align: center;
      padding: 80px 20px;
      color: var(--muted);
    }}
    .empty-icon {{ font-size: 48px; margin-bottom: 16px; opacity: 0.4; }}
    .empty p {{ font-size: 14px; }}

    /* —— SCROLL BAR —— */
    ::-webkit-scrollbar {{ width: 6px; }}
    ::-webkit-scrollbar-track {{ background: transparent; }}
    ::-webkit-scrollbar-thumb {{ background: var(--surface2); border-radius: 3px; }}
    ::-webkit-scrollbar-thumb:hover {{ background: var(--accent); }}

    /* —— FOOTER —— */
    footer {{
      text-align: center;
      padding: 20px;
      font-size: 11px;
      color: var(--muted);
      border-top: 1px solid var(--border);
      letter-spacing: 0.5px;
    }}

    /* —— RESPONSIVE —— */
    @media (max-width: 600px) {{
      #search {{ width: 140px; }}
      #search:focus {{ width: 170px; }}
      .count-badge {{ display: none; }}
    }}
  </style>
</head>
<body>

<!-- Ambient background -->
<div class="orb orb-1"></div>
<div class="orb orb-2"></div>
<div class="orb orb-3"></div>

<!-- Header -->
<header>
  <div class="logo">NOVA</div>
  <div class="header-right">
    <span class="count-badge"><strong>{total}</strong> titles</span>
    <div class="search-wrap">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/>
      </svg>
      <input id="search" type="text" placeholder="Search titles…" oninput="filterMovies(this.value)"/>
    </div>
  </div>
</header>

<!-- Hero -->
<div class="hero">
  <h2>YOUR <span>PRIVATE</span><br>CINEMA</h2>
  <p>Stream your entire collection — no ads, no limits.</p>
</div>

<div class="section-label">Songs & Movies</div>

<!-- Grid -->
<div class="grid" id="grid">
  {cards_html}
</div>

<!-- Modal -->
<div id="modal" onclick="closeOnBackdrop(event)">
  <div class="modal-box">
    <div class="modal-header">
      <span class="modal-title" id="modal-title">—</span>
      <button class="modal-close" onclick="closeModal()" title="Close">✕</button>
    </div>
    <video id="modal-video" controls preload="metadata"></video>
  </div>
</div>

<footer>NOVA STREAM &nbsp;·&nbsp; Built with ♥ &nbsp;·&nbsp; {total} movies loaded</footer>

<script>
  // —— MODAL ——
  function openModal(url, title) {{
    const modal = document.getElementById('modal');
    const video = document.getElementById('modal-video');
    document.getElementById('modal-title').textContent = title;
    video.src = url;
    modal.classList.add('open');
    document.body.style.overflow = 'hidden';
  }}

  function closeModal() {{
    const modal = document.getElementById('modal');
    const video = document.getElementById('modal-video');
    modal.classList.remove('open');
    video.pause();
    video.src = '';
    document.body.style.overflow = '';
  }}

  function closeOnBackdrop(e) {{
    if (e.target === document.getElementById('modal')) closeModal();
  }}

  document.addEventListener('keydown', e => {{
    if (e.key === 'Escape') closeModal();
  }});

  // —— SEARCH / FILTER ——
  function filterMovies(query) {{
    const q = query.toLowerCase().trim();
    const cards = document.querySelectorAll('.card');
    let visible = 0;

    cards.forEach(card => {{
      const match = !q || card.dataset.title.includes(q);
      card.style.display = match ? '' : 'none';
      if (match) visible++;
    }});

    // Empty state
    let empty = document.getElementById('empty-state');
    if (!visible) {{
      if (!empty) {{
        empty = document.createElement('div');
        empty.id = 'empty-state';
        empty.className = 'empty';
        empty.innerHTML = '<div class="empty-icon">🔍</div><p>No movies match "<strong>' + query + '</strong>"</p>';
        document.getElementById('grid').appendChild(empty);
      }}
    }} else if (empty) {{
      empty.remove();
    }}
  }}

  // —— INTERSECTION OBSERVER for scroll animations ——
  const observer = new IntersectionObserver((entries) => {{
    entries.forEach(entry => {{
      if (entry.isIntersecting) {{
        entry.target.style.animationPlayState = 'running';
        observer.unobserve(entry.target);
      }}
    }});
  }}, {{ threshold: 0.08 }});

  document.querySelectorAll('.card').forEach(card => {{
    card.style.animationPlayState = 'paused';
    observer.observe(card);
  }});
</script>
</body>
</html>"""


def save_html(content):
    with open(HTML_FILE, "w", encoding="utf-8") as f:
        f.write(content)


def rebuild_html():
    movies = load_movies()
    for movie in movies:
        if "category" not in movie:
            movie["category"] = get_category(movie.get("duration", 0))
    movies = remove_duplicates(movies)
    html_content = generate_html(movies)
    save_html(html_content)


def save_to_json(data):
    with open(DB_FILE, "r", encoding="utf-8") as f:
        db = json.load(f)

    db["movies"].append(data)

    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, indent=4)

    rebuild_html()


@app.on_message(filters.video | filters.document)
async def get_file(client, message):
    file = message.video or message.document
    duration = getattr(file, "duration", 0) or 0
    category = get_category(duration)

    movie_data = {
        "id": str(message.id),
        "title": file.file_name.split(".")[0],
        "file_name": file.file_name,
        "file_id": file.file_id,
        "file_size": file.file_size,
        "duration": duration,
        "category": category,
        "type": "series"
    }

    save_to_json(movie_data)

    print("✅ SAVED TO JSON:", movie_data)

    await message.reply_text("✅ Stored in database!")


def main():
    rebuild_html()
    print("🚀 Bot Started...")
    app.run()


if __name__ == "__main__":
    main()
