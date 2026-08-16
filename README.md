# QR Studio

A modern, full-stack QR code generator with advanced styling capabilities and logo integration.

## ✨ Features

- 🎨 **Advanced Styling**: 6 module styles, custom colors, and eyes with independent frame/ball shapes, roundness and color
- 🖼️ **Logo Integration**: Upload and position logos with smart background handling
- 🎯 **Quick Presets**: 6 built-in styles (Classic, Modern, Dots, Retro, Dark, Neon)
- 📱 **Responsive Design**: Works seamlessly across all devices
- 🚀 **High Performance**: Optimized image processing with abuse protection
- 🔗 **API-First**: RESTful API for easy integration

## Quick Start

### Development

```bash
# Clone and start with Docker (recommended)
git clone <repository-url>
cd qr-studio
docker-compose up -d

# Access the application
# Frontend: http://localhost:5173
# Backend API: http://localhost:8000/docs
```

**Manual Setup:**

```bash
# Backend
cd backend && pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend (new terminal)
cd frontend && npm install && npm run dev
```

**Testing:**

```bash
cd frontend
npm test              # unit tests
npm run test:e2e      # Playwright visual/e2e tests
```

### 🚀 Production Deployment

Deploy for **FREE** using GitHub and Render.com:

1. Fork this repository
2. Enable GitHub Pages: **Settings → Pages → GitHub Actions**
3. Deploy backend to Render.com using `render.yaml`
4. Set environment variables in the Render dashboard

See **[DEPLOYMENT.md](DEPLOYMENT.md)** for detailed instructions.

## API Usage

### Generate QR Code

```bash
curl -X POST "http://localhost:8000/api/v1/qr/generate-form" \
  -F "url=https://example.com" \
  -F "style=rounded" \
  -F "eye_frame=rounded" \
  -F "eye_ball=circle" \
  -F "eye_color=#E11D48" \
  -F "dark_color=#000000" \
  -F "light_color=#FFFFFF" \
  -F "size=1024" \
  -F "format=svg" \
  -F "logo=@logo.png"
```

### Get Available Presets

```bash
curl "http://localhost:8000/api/v1/qr/presets"
```

### Validate URL

```bash
curl "http://localhost:8000/api/v1/qr/validate-url?url=https://example.com"
```

## 🛠️ Tech Stack

- **Backend**: FastAPI, Python, Pillow, qrcode, Redis
- **Frontend**: React 18, TypeScript, Vite, shadcn/ui, Tailwind CSS
- **Deployment**: GitHub Actions, Render.com, GitHub Pages
- **Testing**: Vitest, Playwright, pytest, mypy, pytest-asyncio

## 📖 Documentation

- **[Deployment Guide](DEPLOYMENT.md)** - Free deployment instructions
- **API Docs**: Available at `/docs` endpoint
- **Live Demo**: [QR Studio](https://adam-olser.github.io/qr-studio/)

## Contributing

Read [docs/architecture.md](docs/architecture.md) and [docs/rules.md](docs/rules.md) first. Every rule there names the check that enforces it, and PR titles follow Conventional Commits.

## License

MIT License
