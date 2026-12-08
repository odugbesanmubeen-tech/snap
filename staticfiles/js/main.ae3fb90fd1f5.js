// SnapSpace shared frontend behavior. No frameworks; small, defensive vanilla JS.

document.addEventListener('DOMContentLoaded', () => {
  initToasts();
  initModals();
  initStoryProgress();
  initCamera();
  initUploadPreviews();
  initUsernameCheck();
  initConfirmDialogs();
});

// ---------------------------------------------------------------------------
// Toasts (auto-dismiss Django messages)
// ---------------------------------------------------------------------------
function initToasts() {
  document.querySelectorAll('[data-toast]').forEach((toast, i) => {
    setTimeout(() => {
      toast.classList.add('opacity-0', '-translate-y-2');
      setTimeout(() => toast.remove(), 300);
    }, 4500 + i * 300);

    const closeBtn = toast.querySelector('[data-toast-close]');
    if (closeBtn) {
      closeBtn.addEventListener('click', () => toast.remove());
    }
  });
}

// ---------------------------------------------------------------------------
// Modals (data-modal-target / data-modal-close)
// ---------------------------------------------------------------------------
function initModals() {
  document.querySelectorAll('[data-modal-open]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const target = document.getElementById(btn.dataset.modalOpen);
      if (target) {
        target.classList.remove('hidden');
        document.body.classList.add('overflow-hidden');
      }
    });
  });
  document.querySelectorAll('[data-modal-close]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const modal = btn.closest('[data-modal]');
      if (modal) {
        modal.classList.add('hidden');
        document.body.classList.remove('overflow-hidden');
      }
    });
  });
  document.querySelectorAll('[data-modal]').forEach((modal) => {
    modal.addEventListener('click', (e) => {
      if (e.target === modal) {
        modal.classList.add('hidden');
        document.body.classList.remove('overflow-hidden');
      }
    });
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      document.querySelectorAll('[data-modal]:not(.hidden)').forEach((modal) => {
        modal.classList.add('hidden');
        document.body.classList.remove('overflow-hidden');
      });
    }
  });
}

// ---------------------------------------------------------------------------
// Story viewer: animated progress bar + keyboard nav
// ---------------------------------------------------------------------------
function initStoryProgress() {
  const bar = document.getElementById('story-progress-fill');
  const nextUrl = document.body.dataset.storyNext;
  if (!bar) return;

  const duration = 6000;
  requestAnimationFrame(() => {
    bar.style.transition = `width ${duration}ms linear`;
    bar.style.width = '100%';
  });

  const timer = setTimeout(() => {
    if (nextUrl) window.location.href = nextUrl;
  }, duration);

  document.addEventListener('keydown', (e) => {
    const prevUrl = document.body.dataset.storyPrev;
    if (e.key === 'ArrowRight' && nextUrl) window.location.href = nextUrl;
    if (e.key === 'ArrowLeft' && prevUrl) window.location.href = prevUrl;
  });

  window.addEventListener('beforeunload', () => clearTimeout(timer));
}

// ---------------------------------------------------------------------------
// Camera: getUserMedia preview + capture to hidden file input
// ---------------------------------------------------------------------------
function initCamera() {
  const video = document.getElementById('camera-preview');
  const canvas = document.getElementById('camera-canvas');
  const captureBtn = document.getElementById('camera-capture-btn');
  const switchBtn = document.getElementById('camera-switch-btn');
  const fileInput = document.getElementById('id_media');
  const previewImg = document.getElementById('captured-preview');
  const retakeBtn = document.getElementById('camera-retake-btn');
  const cameraWrap = document.getElementById('camera-live-wrap');

  if (!video || !canvas) return;

  let currentFacing = 'user';
  let stream = null;

  async function startCamera() {
    try {
      if (stream) stream.getTracks().forEach((t) => t.stop());
      stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: currentFacing },
        audio: false,
      });
      video.srcObject = stream;
      video.classList.remove('hidden');
      document.getElementById('camera-unavailable')?.classList.add('hidden');
    } catch (err) {
      document.getElementById('camera-unavailable')?.classList.remove('hidden');
    }
  }

  startCamera();

  if (switchBtn) {
    switchBtn.addEventListener('click', () => {
      currentFacing = currentFacing === 'user' ? 'environment' : 'user';
      startCamera();
    });
  }

  if (captureBtn) {
    captureBtn.addEventListener('click', () => {
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      canvas.toBlob((blob) => {
        const file = new File([blob], `snap-${Date.now()}.png`, { type: 'image/png' });
        const dt = new DataTransfer();
        dt.items.add(file);
        if (fileInput) fileInput.files = dt.files;
        if (previewImg) {
          previewImg.src = URL.createObjectURL(blob);
          previewImg.classList.remove('hidden');
        }
        cameraWrap?.classList.add('hidden');
        retakeBtn?.classList.remove('hidden');
      }, 'image/png');
    });
  }

  if (retakeBtn) {
    retakeBtn.addEventListener('click', () => {
      previewImg?.classList.add('hidden');
      cameraWrap?.classList.remove('hidden');
      retakeBtn.classList.add('hidden');
      if (fileInput) fileInput.value = '';
    });
  }
}

// ---------------------------------------------------------------------------
// Generic file upload preview + progress simulation for forms
// ---------------------------------------------------------------------------
function initUploadPreviews() {
  document.querySelectorAll('[data-upload-input]').forEach((input) => {
    const previewId = input.dataset.uploadInput;
    const preview = document.getElementById(previewId);
    input.addEventListener('change', () => {
      const file = input.files[0];
      if (!file || !preview) return;

      const validTypes = ['image/jpeg', 'image/png', 'image/gif', 'image/webp', 'video/mp4', 'video/webm'];
      if (!validTypes.includes(file.type)) {
        alert('Unsupported file type. Please upload a JPG, PNG, GIF, WEBP, MP4, or WEBM file.');
        input.value = '';
        return;
      }
      if (file.size > 10 * 1024 * 1024) {
        alert('File is too large. Max size is 10MB.');
        input.value = '';
        return;
      }

      const url = URL.createObjectURL(file);
      preview.innerHTML = '';
      const el = file.type.startsWith('video') ? document.createElement('video') : document.createElement('img');
      el.src = url;
      el.className = 'w-full h-full object-cover rounded-2xl';
      if (el.tagName === 'VIDEO') {
        el.controls = true;
      }
      preview.appendChild(el);
      preview.classList.remove('hidden');
    });
  });

  // Upload progress bar simulation on form submit (real progress needs XHR;
  // this gives users clear feedback that something is happening)
  document.querySelectorAll('form[data-upload-form]').forEach((form) => {
    form.addEventListener('submit', () => {
      const bar = form.querySelector('[data-upload-progress]');
      const submitBtn = form.querySelector('[type="submit"]');
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.dataset.originalText = submitBtn.textContent;
        submitBtn.textContent = 'Uploading…';
      }
      if (bar) {
        bar.classList.remove('hidden');
        let width = 0;
        const interval = setInterval(() => {
          width = Math.min(width + Math.random() * 20, 90);
          bar.querySelector('div').style.width = width + '%';
        }, 200);
        window.addEventListener('beforeunload', () => clearInterval(interval));
      }
    });
  });
}

// ---------------------------------------------------------------------------
// Live username availability check on signup
// ---------------------------------------------------------------------------
function initUsernameCheck() {
  const input = document.getElementById('id_username');
  const status = document.getElementById('username-status');
  const checkUrl = document.body.dataset.checkUsernameUrl;
  if (!input || !status || !checkUrl) return;

  let debounceTimer;
  input.addEventListener('input', () => {
    clearTimeout(debounceTimer);
    const value = input.value.trim();
    if (!value) {
      status.textContent = '';
      return;
    }
    status.textContent = 'Checking…';
    status.className = 'text-xs text-gray-400 mt-1';
    debounceTimer = setTimeout(async () => {
      try {
        const res = await fetch(`${checkUrl}?username=${encodeURIComponent(value)}`);
        const data = await res.json();
        if (data.available) {
          status.textContent = '✓ Username is available';
          status.className = 'text-xs text-green-600 mt-1';
        } else {
          status.textContent = '✕ Username is taken';
          status.className = 'text-xs text-red-500 mt-1';
        }
      } catch (e) {
        status.textContent = '';
      }
    }, 400);
  });
}

// ---------------------------------------------------------------------------
// Confirmation dialogs for destructive actions
// ---------------------------------------------------------------------------
function initConfirmDialogs() {
  document.querySelectorAll('[data-confirm]').forEach((form) => {
    form.addEventListener('submit', (e) => {
      const msg = form.dataset.confirm || 'Are you sure?';
      if (!window.confirm(msg)) {
        e.preventDefault();
      }
    });
  });
}

// ---------------------------------------------------------------------------
// AJAX like button (progressive enhancement; falls back to normal form post)
// ---------------------------------------------------------------------------
document.addEventListener('submit', async (e) => {
  const form = e.target;
  if (!form.matches('[data-like-form]')) return;
  e.preventDefault();
  const btn = form.querySelector('[data-like-btn]');
  const countEl = form.querySelector('[data-like-count]');
  try {
    const res = await fetch(form.action, {
      method: 'POST',
      headers: { 'X-Requested-With': 'XMLHttpRequest' },
      body: new FormData(form),
    });
    const data = await res.json();
    if (countEl) countEl.textContent = data.count;
    if (btn) btn.classList.toggle('text-yellow-500', data.liked);
  } catch (err) {
    form.submit();
  }
});
