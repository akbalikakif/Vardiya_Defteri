// static/js/mobile-polish-safe.js - Template-Safe Mobile Enhancements
// Bu dosya mevcut template'leri hiç bozmaz, sadece iyileştirmeler ekler

class SafeMobilePolish {
    constructor() {
        this.isTouch = 'ontouchstart' in window || navigator.maxTouchPoints > 0;
        this.gestureStartX = 0;
        this.gestureStartY = 0;
        this.isGesturing = false;

        // Only initialize if this is a touch device
        if (this.isTouch) {
            this.init();
        }
    }

    init() {
        // Wait for DOM to be fully loaded
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => this.setupEnhancements());
        } else {
            this.setupEnhancements();
        }
    }

    setupEnhancements() {
        // Only add enhancements that don't break existing functionality
        this.addTouchFeedback();
        this.addSwipeNavigation();
        this.addPullToRefresh();
        this.addPerformanceOptimizations();
        this.addAccessibilityEnhancements();
    }

    // Touch Feedback - Sadece mevcut elemanlara feedback ekler
    addTouchFeedback() {
        const style = document.createElement('style');
        style.textContent = `
            /* Touch feedback - sadece dokunmatik cihazlarda */
            @media (pointer: coarse) {
                .btn:active, 
                .nav-link:active, 
                .dropdown-item:active,
                .card:active {
                    transform: scale(0.98) !important;
                    transition: transform 0.1s ease !important;
                }
                
                /* Ripple effect için container hazırlığı */
                .btn, .nav-link, .dropdown-item {
                    position: relative;
                    overflow: hidden;
                }
            }
        `;
        document.head.appendChild(style);

        // Add ripple effect to buttons
        this.addRippleEffect();
    }

    addRippleEffect() {
        document.addEventListener('touchstart', (e) => {
            const target = e.target.closest('.btn, .nav-link, .dropdown-item');
            if (!target || target.disabled) return;

            const rect = target.getBoundingClientRect();
            const ripple = document.createElement('span');
            const size = Math.max(rect.width, rect.height);
            const x = e.touches[0].clientX - rect.left - size / 2;
            const y = e.touches[0].clientY - rect.top - size / 2;

            ripple.style.cssText = `
                position: absolute;
                border-radius: 50%;
                background: rgba(255, 255, 255, 0.6);
                width: ${size}px;
                height: ${size}px;
                left: ${x}px;
                top: ${y}px;
                transform: scale(0);
                animation: ripple 0.6s linear;
                pointer-events: none;
                z-index: 0;
            `;

            // Add ripple animation if not exists
            if (!document.getElementById('ripple-animation')) {
                const animStyle = document.createElement('style');
                animStyle.id = 'ripple-animation';
                animStyle.textContent = `
                    @keyframes ripple {
                        to { transform: scale(4); opacity: 0; }
                    }
                `;
                document.head.appendChild(animStyle);
            }

            target.appendChild(ripple);
            setTimeout(() => ripple.remove(), 600);
        }, { passive: true });
    }

    // Swipe Navigation - Mevcut navigation'ı bozmaz
    addSwipeNavigation() {
        let startX = 0;
        let startY = 0;

        document.addEventListener('touchstart', (e) => {
            if (e.touches.length !== 1) return;
            startX = e.touches[0].clientX;
            startY = e.touches[0].clientY;
            this.isGesturing = true;
        }, { passive: true });

        document.addEventListener('touchend', (e) => {
            if (!this.isGesturing) return;
            this.isGesturing = false;

            const endX = e.changedTouches[0].clientX;
            const endY = e.changedTouches[0].clientY;
            const deltaX = endX - startX;
            const deltaY = endY - startY;

            // Only trigger if swipe is primarily horizontal
            if (Math.abs(deltaX) > 80 && Math.abs(deltaX) > Math.abs(deltaY)) {
                if (deltaX > 0) {
                    this.handleSwipeRight();
                } else {
                    this.handleSwipeLeft();
                }
            }
        }, { passive: true });
    }

    handleSwipeRight() {
        // Try to go back or show menu
        const backBtn = document.querySelector('[onclick*="back"], [href*="back"]');
        const menuToggle = document.querySelector('.navbar-toggler');

        if (backBtn && !backBtn.disabled) {
            this.showSwipeFeedback('⬅️');
            setTimeout(() => backBtn.click(), 100);
        } else if (menuToggle && !menuToggle.classList.contains('show')) {
            this.showSwipeFeedback('☰');
            setTimeout(() => menuToggle.click(), 100);
        }
    }

    handleSwipeLeft() {
        // Try to close menu if open
        const menuToggle = document.querySelector('.navbar-toggler');
        const navbarCollapse = document.querySelector('.navbar-collapse.show');

        if (navbarCollapse) {
            this.showSwipeFeedback('✕');
            setTimeout(() => {
                if (menuToggle) menuToggle.click();
            }, 100);
        }
    }

    showSwipeFeedback(icon) {
        const feedback = document.createElement('div');
        feedback.textContent = icon;
        feedback.style.cssText = `
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: rgba(0, 0, 0, 0.7);
            color: white;
            padding: 1rem;
            border-radius: 50px;
            font-size: 1.5rem;
            z-index: 9999;
            pointer-events: none;
            animation: swipeFeedback 0.5s ease;
        `;

        // Add animation if not exists
        if (!document.getElementById('swipe-feedback-animation')) {
            const animStyle = document.createElement('style');
            animStyle.id = 'swipe-feedback-animation';
            animStyle.textContent = `
                @keyframes swipeFeedback {
                    0% { opacity: 0; transform: translate(-50%, -50%) scale(0.5); }
                    50% { opacity: 1; transform: translate(-50%, -50%) scale(1.1); }
                    100% { opacity: 0; transform: translate(-50%, -50%) scale(1); }
                }
            `;
            document.head.appendChild(animStyle);
        }

        document.body.appendChild(feedback);
        setTimeout(() => feedback.remove(), 500);

        // Haptic feedback if available
        if ('vibrate' in navigator) {
            navigator.vibrate(10);
        }
    }

    // Pull to Refresh - Sadece scroll top'ta
    addPullToRefresh() {
        let startY = 0;
        let currentY = 0;
        let isPulling = false;

        document.addEventListener('touchstart', (e) => {
            if (window.scrollY === 0 && e.touches.length === 1) {
                startY = e.touches[0].clientY;
                isPulling = true;
            }
        }, { passive: true });

        document.addEventListener('touchmove', (e) => {
            if (!isPulling || window.scrollY > 0) return;

            currentY = e.touches[0].clientY;
            const deltaY = currentY - startY;

            if (deltaY > 0) {
                const progress = Math.min(deltaY / 80, 1);
                this.showPullToRefreshIndicator(progress);

                // Add slight resistance
                if (deltaY > 20) {
                    document.body.style.transform = `translateY(${Math.min(deltaY * 0.3, 20)}px)`;
                    document.body.style.transition = 'none';
                }
            }
        }, { passive: false });

        document.addEventListener('touchend', () => {
            if (!isPulling) return;

            isPulling = false;
            const deltaY = currentY - startY;

            // Reset body position
            document.body.style.transform = '';
            document.body.style.transition = 'transform 0.3s ease';

            if (deltaY > 80) {
                this.performRefresh();
            } else {
                this.hidePullToRefreshIndicator();
            }
        }, { passive: true });
    }

    showPullToRefreshIndicator(progress) {
        let indicator = document.getElementById('pull-refresh-indicator');

        if (!indicator) {
            indicator = document.createElement('div');
            indicator.id = 'pull-refresh-indicator';
            indicator.innerHTML = '↻';
            indicator.style.cssText = `
                position: fixed;
                top: -40px;
                left: 50%;
                transform: translateX(-50%);
                background: #007bff;
                color: white;
                width: 40px;
                height: 40px;
                border-radius: 50%;
                display: flex;
                align-items: center;
                justify-content: center;
                z-index: 1000;
                font-size: 1.2rem;
                transition: all 0.3s ease;
            `;
            document.body.appendChild(indicator);
        }

        indicator.style.top = `${-40 + (progress * 50)}px`;
        indicator.style.opacity = progress;
        indicator.style.transform = `translateX(-50%) rotate(${progress * 360}deg)`;

        if (progress >= 1) {
            indicator.style.background = '#28a745';
            if ('vibrate' in navigator) {
                navigator.vibrate(10);
            }
        }
    }

    hidePullToRefreshIndicator() {
        const indicator = document.getElementById('pull-refresh-indicator');
        if (indicator) {
            indicator.style.opacity = '0';
            indicator.style.top = '-40px';
        }
    }

    performRefresh() {
        const indicator = document.getElementById('pull-refresh-indicator');
        if (indicator) {
            indicator.style.animation = 'spin 1s linear infinite';
            indicator.innerHTML = '⟲';
        }

        // Add spin animation if not exists
        if (!document.getElementById('spin-animation')) {
            const animStyle = document.createElement('style');
            animStyle.id = 'spin-animation';
            animStyle.textContent = `
                @keyframes spin {
                    from { transform: translateX(-50%) rotate(0deg); }
                    to { transform: translateX(-50%) rotate(360deg); }
                }
            `;
            document.head.appendChild(animStyle);
        }

        // Simulate refresh - replace with actual refresh logic
        setTimeout(() => {
            window.location.reload();
        }, 1000);
    }

    // Performance Optimizations - Template'i bozmaz
    addPerformanceOptimizations() {
        // Lazy load images
        this.setupLazyLoading();

        // Optimize scrolling
        this.optimizeScrolling();

        // Add GPU acceleration to animated elements
        this.addGPUAcceleration();
    }

    setupLazyLoading() {
        if ('IntersectionObserver' in window) {
            const imageObserver = new IntersectionObserver((entries) => {
                entries.forEach(entry => {
                    if (entry.isIntersecting) {
                        const img = entry.target;
                        if (img.dataset.src) {
                            img.src = img.dataset.src;
                            img.removeAttribute('data-src');
                            imageObserver.unobserve(img);
                        }
                    }
                });
            });

            // Observe images with data-src
            document.querySelectorAll('img[data-src]').forEach(img => {
                imageObserver.observe(img);
            });
        }
    }

    optimizeScrolling() {
        let ticking = false;

        const optimizedScroll = () => {
            // Hide/show navbar on scroll (if exists)
            const navbar = document.querySelector('.navbar');
            if (navbar) {
                if (window.scrollY > 100) {
                    navbar.style.transform = 'translateY(-100%)';
                } else {
                    navbar.style.transform = 'translateY(0)';
                }
            }
            ticking = false;
        };

        window.addEventListener('scroll', () => {
            if (!ticking) {
                requestAnimationFrame(optimizedScroll);
                ticking = true;
            }
        }, { passive: true });
    }

    addGPUAcceleration() {
        const style = document.createElement('style');
        style.textContent = `
            .navbar, .card, .btn, .modal {
                transform: translateZ(0);
                will-change: auto;
            }
        `;
        document.head.appendChild(style);
    }

    // Accessibility Enhancements
    addAccessibilityEnhancements() {
        // Add focus visible for keyboard navigation
        const style = document.createElement('style');
        style.textContent = `
            .focus-visible {
                outline: 3px solid #007bff !important;
                outline-offset: 2px !important;
            }
            
            /* Reduce motion for users who prefer it */
            @media (prefers-reduced-motion: reduce) {
                *, *::before, *::after {
                    animation-duration: 0.01ms !important;
                    animation-iteration-count: 1 !important;
                    transition-duration: 0.01ms !important;
                }
            }
        `;
        document.head.appendChild(style);

        // Add keyboard navigation improvements
        this.improveKeyboardNavigation();
    }

    improveKeyboardNavigation() {
        // Better focus management for dropdowns
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                // Close any open dropdowns
                document.querySelectorAll('.dropdown-menu.show').forEach(menu => {
                    const dropdown = bootstrap.Dropdown.getInstance(menu.previousElementSibling);
                    if (dropdown) dropdown.hide();
                });

                // Close any open modals
                document.querySelectorAll('.modal.show').forEach(modal => {
                    const bsModal = bootstrap.Modal.getInstance(modal);
                    if (bsModal) bsModal.hide();
                });
            }
        });
    }
}

// Auto-initialize when script loads (safe initialization)
(function() {
    // Only initialize on mobile devices to avoid affecting desktop
    const isMobile = /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent)
                   || window.innerWidth <= 768
                   || 'ontouchstart' in window;

    if (isMobile) {
        new SafeMobilePolish();

        // Add body class for CSS targeting
        document.body.classList.add('mobile-enhanced');

        console.log('📱 Mobile Polish: Enhanced mobile experience activated');
    }
})();

// Export for manual initialization if needed
window.SafeMobilePolish = SafeMobilePolish;