(function (global) {
    'use strict';

    /**
     * Initialize an interactive answer booklet image swiper with zoom, rotation,
     * keyboard navigation, and optional native PDF viewer toggle.
     */
    function initBookletSwiper(options) {
        const cfg = options || {};
        const totalPages = parseInt(cfg.totalPages, 10) || 0;
        const maxZoom = cfg.maxZoom || 2.2;
        const minZoom = cfg.minZoom || 0.6;

        let currentPage = 1;
        let zoom = 1.0;
        let rotation = 0;

        const track = document.getElementById(cfg.trackId || 'swiperTrack');
        const viewport = document.getElementById(cfg.viewportId || 'swiperViewport');
        const swiperContainer = document.getElementById(cfg.swiperContainerId || 'swiperContainer');
        const nativePdfContainer = document.getElementById(cfg.nativePdfContainerId || 'nativePdfContainer');
        const btnPrev = document.getElementById(cfg.prevBtnId || 'btnBookletPrev');
        const btnNext = document.getElementById(cfg.nextBtnId || 'btnBookletNext');
        const pageSelect = document.getElementById(cfg.pageSelectId || 'bookletPageSelect');
        const pageNumLabel = cfg.pageNumLabelId ? document.getElementById(cfg.pageNumLabelId) : null;
        const zoomLabel = document.getElementById(cfg.zoomLabelId || 'zoomLabel');
        const btnZoomIn = document.getElementById(cfg.zoomInId || 'btnZoomIn');
        const btnZoomOut = document.getElementById(cfg.zoomOutId || 'btnZoomOut');
        const btnZoomReset = document.getElementById(cfg.zoomResetId || 'btnZoomReset');
        const btnRotate = document.getElementById(cfg.rotateBtnId || 'btnRotateBooklet');
        const btnToggleMode = document.getElementById(cfg.toggleModeBtnId || 'btnToggleViewerMode');
        const thumbBtns = document.querySelectorAll(cfg.thumbSelector || '.thumb-btn');
        const zoomWrappers = document.querySelectorAll(cfg.zoomWrapperSelector || '.booklet-zoom-wrapper');
        const jumpPageBtns = document.querySelectorAll(cfg.jumpBtnSelector || '.btn-jump-page');
        const pdfToggleLabel = cfg.pdfToggleLabel || '<span>📄 PDF</span>';
        const swiperToggleLabel = cfg.swiperToggleLabel || '<span>📖 Swiper</span>';

        // If no rasterized JPEG pages exist, fall back directly to the native PDF container
        if (totalPages === 0 && swiperContainer && nativePdfContainer) {
            swiperContainer.classList.add('hidden');
            nativePdfContainer.classList.remove('hidden');
            if (btnToggleMode) {
                btnToggleMode.classList.add('hidden');
            }
            return;
        }

        function updateView() {
            if (track) {
                track.style.transform = `translateX(-${(currentPage - 1) * 100}%)`;
            }
            if (pageSelect) {
                pageSelect.value = currentPage;
            }
            if (pageNumLabel) {
                pageNumLabel.innerText = currentPage;
            }
            if (btnPrev) {
                btnPrev.disabled = currentPage <= 1;
            }
            if (btnNext) {
                btnNext.disabled = currentPage >= totalPages;
            }

            thumbBtns.forEach(function (btn) {
                const target = parseInt(btn.dataset.targetPage || btn.dataset.target, 10);
                if (target === currentPage) {
                    btn.classList.add('border-emerald-400', 'bg-emerald-500/20', 'scale-105');
                    btn.classList.remove('border-transparent', 'opacity-60');
                } else {
                    btn.classList.remove('border-emerald-400', 'bg-emerald-500/20', 'scale-105');
                    btn.classList.add('border-transparent', 'opacity-60');
                }
            });
        }

        function setPage(pageNum) {
            if (totalPages <= 0) return;
            if (pageNum < 1) pageNum = 1;
            if (pageNum > totalPages) pageNum = totalPages;
            currentPage = pageNum;
            updateView();
        }

        if (btnPrev) {
            btnPrev.addEventListener('click', function () { setPage(currentPage - 1); });
        }
        if (btnNext) {
            btnNext.addEventListener('click', function () { setPage(currentPage + 1); });
        }
        if (pageSelect) {
            pageSelect.addEventListener('change', function (e) { setPage(parseInt(e.target.value, 10)); });
        }

        thumbBtns.forEach(function (btn) {
            btn.addEventListener('click', function () {
                const target = parseInt(btn.dataset.targetPage || btn.dataset.target, 10);
                setPage(target);
            });
        });

        jumpPageBtns.forEach(function (btn) {
            btn.addEventListener('click', function () {
                const target = parseInt(btn.dataset.target, 10);
                if (target) {
                    setPage(target);
                    if (swiperContainer && swiperContainer.classList.contains('hidden')) {
                        swiperContainer.classList.remove('hidden');
                        if (nativePdfContainer) nativePdfContainer.classList.add('hidden');
                        if (btnToggleMode) btnToggleMode.innerHTML = pdfToggleLabel;
                    }
                }
            });
        });

        // Touch & Mouse Drag Swipe
        let touchStartX = 0;
        let isMouseDown = false;
        let mouseStartX = 0;

        if (viewport) {
            viewport.addEventListener('touchstart', function (e) {
                touchStartX = e.changedTouches[0].screenX;
            }, { passive: true });

            viewport.addEventListener('touchend', function (e) {
                const diff = touchStartX - e.changedTouches[0].screenX;
                if (Math.abs(diff) > 40) {
                    if (diff > 0) setPage(currentPage + 1);
                    else setPage(currentPage - 1);
                }
            }, { passive: true });

            viewport.addEventListener('mousedown', function (e) {
                isMouseDown = true;
                mouseStartX = e.clientX;
            });

            window.addEventListener('mouseup', function (e) {
                if (isMouseDown) {
                    isMouseDown = false;
                    const diffX = mouseStartX - e.clientX;
                    if (Math.abs(diffX) > 50) {
                        if (diffX > 0) setPage(currentPage + 1);
                        else setPage(currentPage - 1);
                    }
                }
            });
        }

        // Keyboard Arrow Navigation
        window.addEventListener('keydown', function (e) {
            const activeTag = document.activeElement ? document.activeElement.tagName.toLowerCase() : '';
            if (['input', 'textarea', 'select'].includes(activeTag)) {
                return;
            }
            if (e.key === 'ArrowRight' || e.key === 'PageDown') {
                e.preventDefault();
                setPage(currentPage + 1);
            } else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {
                e.preventDefault();
                setPage(currentPage - 1);
            }
        });

        // Zoom & Rotation
        function applyZoomTransform() {
            zoomWrappers.forEach(function (wrap) {
                wrap.style.transform = `scale(${zoom}) rotate(${rotation}deg)`;
            });
            if (zoomLabel) {
                zoomLabel.innerText = `${Math.round(zoom * 100)}%`;
            }
        }

        if (btnZoomIn) {
            btnZoomIn.addEventListener('click', function () {
                if (zoom < maxZoom) {
                    zoom = parseFloat((zoom + 0.15).toFixed(2));
                    applyZoomTransform();
                }
            });
        }

        if (btnZoomOut) {
            btnZoomOut.addEventListener('click', function () {
                if (zoom > minZoom) {
                    zoom = parseFloat((zoom - 0.15).toFixed(2));
                    applyZoomTransform();
                }
            });
        }

        if (btnZoomReset) {
            btnZoomReset.addEventListener('click', function () {
                zoom = 1.0;
                rotation = 0;
                applyZoomTransform();
            });
        }

        if (btnRotate) {
            btnRotate.addEventListener('click', function () {
                rotation = (rotation + 90) % 360;
                applyZoomTransform();
            });
        }

        if (btnToggleMode && swiperContainer && nativePdfContainer) {
            btnToggleMode.addEventListener('click', function () {
                const isSwiperVisible = !swiperContainer.classList.contains('hidden');
                if (isSwiperVisible) {
                    swiperContainer.classList.add('hidden');
                    nativePdfContainer.classList.remove('hidden');
                    btnToggleMode.innerHTML = swiperToggleLabel;
                } else {
                    nativePdfContainer.classList.add('hidden');
                    swiperContainer.classList.remove('hidden');
                    btnToggleMode.innerHTML = pdfToggleLabel;
                }
            });
        }

        updateView();
    }

    global.DEVS = global.DEVS || {};
    global.DEVS.initBookletSwiper = initBookletSwiper;
})(window);
