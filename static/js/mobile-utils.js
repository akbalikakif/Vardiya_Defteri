// Mobile-Optimized Form Utilities

class MobileFormUtils {
    constructor() {
        this.init();
    }

    init() {
        this.setupFormEnhancements();
        this.setupMultiSelect();
        this.setupSearchSuggestions();
        this.setupFileUpload();
        this.setupTouchFeedback();
        this.setupFormValidation();
    }

    // Enhanced form interactions for mobile
    setupFormEnhancements() {
        // Auto-resize textareas
        document.querySelectorAll('textarea').forEach(textarea => {
            const autoResize = () => {
                textarea.style.height = 'auto';
                textarea.style.height = Math.min(textarea.scrollHeight, 200) + 'px';
            };

            textarea.addEventListener('input', autoResize);
            textarea.addEventListener('focus', autoResize);

            // Initial resize
            if (textarea.value) {
                autoResize();
            }
        });

        // Floating label enhancement
        document.querySelectorAll('.form-floating .form-control, .form-floating .form-select').forEach(input => {
            const updateLabel = () => {
                const label = input.nextElementSibling;
                if (label && label.tagName === 'LABEL') {
                    if (input.value || input === document.activeElement) {
                        label.classList.add('active');
                    } else {
                        label.classList.remove('active');
                    }
                }
            };

            input.addEventListener('focus', updateLabel);
            input.addEventListener('blur', updateLabel);
            input.addEventListener('input', updateLabel);

            // Initial state
            updateLabel();
        });

        // Prevent iOS zoom on input focus
        if (/iPhone|iPad|iPod/.test(navigator.userAgent)) {
            document.querySelectorAll('input, select, textarea').forEach(element => {
                if (parseFloat(getComputedStyle(element).fontSize) < 16) {
                    element.style.fontSize = '16px';
                }
            });
        }
    }

    // Multi-select component functionality
    setupMultiSelect() {
        document.querySelectorAll('.multi-select-container').forEach(container => {
            const display = container.querySelector('.multi-select-display');
            const dropdown = container.querySelector('.multi-select-dropdown');
            const options = container.querySelectorAll('.multi-select-option');
            const countEl = container.querySelector('.multi-select-count');
            const placeholderEl = container.querySelector('.multi-select-placeholder');

            let selectedValues = [];

            const updateDisplay = () => {
                if (selectedValues.length === 0) {
                    placeholderEl.style.display = 'block';
                    countEl.style.display = 'none';
                } else {
                    placeholderEl.style.display = 'none';
                    countEl.style.display = 'block';
                    countEl.textContent = selectedValues.length;
                }
            };

            const toggleDropdown = (e) => {
                e.stopPropagation();
                const isOpen = dropdown.classList.contains('show');

                // Close all other dropdowns
                document.querySelectorAll('.multi-select-dropdown.show').forEach(dd => {
                    dd.classList.remove('show');
                    dd.parentElement.querySelector('.multi-select-display').classList.remove('active');
                });

                if (!isOpen) {
                    dropdown.classList.add('show');
                    display.classList.add('active');
                } else {
                    dropdown.classList.remove('show');
                    display.classList.remove('active');
                }
            };

            const selectOption = (option, value) => {
                const isSelected = selectedValues.includes(value);

                if (isSelected) {
                    selectedValues = selectedValues.filter(v => v !== value);
                    option.classList.remove('selected');
                } else {
                    selectedValues.push(value);
                    option.classList.add('selected');
                }

                updateDisplay();

                // Update hidden inputs if they exist
                const hiddenInputs = container.parentElement.querySelectorAll('input[type="hidden"]');
                hiddenInputs.forEach(input => input.remove());

                selectedValues.forEach(val => {
                    const hiddenInput = document.createElement('input');
                    hiddenInput.type = 'hidden';
                    hiddenInput.name = container.dataset.name + '[]';
                    hiddenInput.value = val;
                    container.parentElement.appendChild(hiddenInput);
                });
            };

            display.addEventListener('click', toggleDropdown);

            options.forEach(option => {
                const value = option.dataset.value;
                option.addEventListener('click', (e) => {
                    e.stopPropagation();
                    selectOption(option, value);
                });
            });

            // Close on outside click
            document.addEventListener('click', () => {
                dropdown.classList.remove('show');
                display.classList.remove('active');
            });

            // Initialize
            updateDisplay();
        });
    }

    // Search suggestions functionality
    setupSearchSuggestions() {
        document.querySelectorAll('.search-container').forEach(container => {
            const input = container.querySelector('.search-input');
            const suggestions = container.querySelector('.search-suggestions');
            let debounceTimer;
            let currentHighlight = -1;

            const showSuggestions = () => {
                suggestions.classList.add('show');
            };

            const hideSuggestions = () => {
                suggestions.classList.remove('show');
                currentHighlight = -1;
            };

            const performSearch = async (query) => {
                if (query.length < 2) {
                    hideSuggestions();
                    return;
                }

                try {
                    const response = await fetch(`/api/search-suggestions?q=${encodeURIComponent(query)}`);
                    const data = await response.json();

                    if (data.success && data.suggestions.length > 0) {
                        displaySuggestions(data.suggestions);
                        showSuggestions();
                    } else {
                        hideSuggestions();
                    }
                } catch (error) {
                    console.error('Search suggestions error:', error);
                    hideSuggestions();
                }
            };

            const displaySuggestions = (items) => {
                suggestions.innerHTML = items.map((item, index) => `
                    <div class="suggestion-item" data-value="${item.value}" data-index="${index}">
                        <div class="suggestion-icon">
                            <i class="bi bi-${item.icon || 'search'}"></i>
                        </div>
                        <div>
                            <div>${item.title}</div>
                            ${item.subtitle ? `<small class="text-muted">${item.subtitle}</small>` : ''}
                        </div>
                    </div>
                `).join('');
            };

            const selectSuggestion = (value) => {
                input.value = value;
                hideSuggestions();
                input.dispatchEvent(new Event('suggestion-selected', { bubbles: true }));
            };

            const highlightSuggestion = (index) => {
                const items = suggestions.querySelectorAll('.suggestion-item');
                items.forEach((item, i) => {
                    item.classList.toggle('highlighted', i === index);
                });
                currentHighlight = index;
            };

            input.addEventListener('input', (e) => {
                clearTimeout(debounceTimer);
                debounceTimer = setTimeout(() => {
                    performSearch(e.target.value.trim());
                }, 300);
            });

            input.addEventListener('keydown', (e) => {
                const items = suggestions.querySelectorAll('.suggestion-item');

                switch (e.key) {
                    case 'ArrowDown':
                        e.preventDefault();
                        currentHighlight = Math.min(currentHighlight + 1, items.length - 1);
                        highlightSuggestion(currentHighlight);
                        break;
                    case 'ArrowUp':
                        e.preventDefault();
                        currentHighlight = Math.max(currentHighlight - 1, -1);
                        highlightSuggestion(currentHighlight);
                        break;
                    case 'Enter':
                        e.preventDefault();
                        if (currentHighlight >= 0 && items[currentHighlight]) {
                            selectSuggestion(items[currentHighlight].dataset.value);
                        }
                        break;
                    case 'Escape':
                        hideSuggestions();
                        break;
                }
            });

            suggestions.addEventListener('click', (e) => {
                const item = e.target.closest('.suggestion-item');
                if (item) {
                    selectSuggestion(item.dataset.value);
                }
            });

            // Close on outside click
            document.addEventListener('click', (e) => {
                if (!container.contains(e.target)) {
                    hideSuggestions();
                }
            });
        });
    }

    // File upload with drag & drop
    setupFileUpload() {
        document.querySelectorAll('.file-upload-container').forEach(container => {
            const area = container.querySelector('.file-upload-area');
            const input = container.querySelector('.file-upload-input');
            const textEl = container.querySelector('.file-upload-text');

            let selectedEl = container.querySelector('.file-selected');

            const showSelectedFile = (file) => {
                if (!selectedEl) {
                    selectedEl = document.createElement('div');
                    selectedEl.className = 'file-selected';
                    container.appendChild(selectedEl);
                }

                selectedEl.innerHTML = `
                    <i class="bi bi-file-earmark-check"></i>
                    <span>${file.name} (${this.formatFileSize(file.size)})</span>
                    <button type="button" class="btn btn-sm btn-outline-danger ms-auto" onclick="this.parentElement.remove(); this.closest('.file-upload-container').querySelector('.file-upload-input').value = '';">
                        <i class="bi bi-x"></i>
                    </button>
                `;
            };

            const handleFiles = (files) => {
                if (files.length > 0) {
                    const file = files[0];
                    showSelectedFile(file);
                }
            };

            area.addEventListener('click', () => input.click());

            input.addEventListener('change', (e) => {
                handleFiles(e.target.files);
            });

            // Drag & Drop
            area.addEventListener('dragover', (e) => {
                e.preventDefault();
                area.classList.add('drag-over');
            });

            area.addEventListener('dragleave', () => {
                area.classList.remove('drag-over');
            });

            area.addEventListener('drop', (e) => {
                e.preventDefault();
                area.classList.remove('drag-over');

                const files = Array.from(e.dataTransfer.files);
                if (files.length > 0) {
                    input.files = e.dataTransfer.files;
                    handleFiles(files);
                }
            });
        });
    }

    // Touch feedback for better UX
    setupTouchFeedback() {
        if ('ontouchstart' in window) {
            const addTouchFeedback = (selector, scaleEffect = 0.98) => {
                document.querySelectorAll(selector).forEach(element => {
                    let touchStart = false;

                    element.addEventListener('touchstart', () => {
                        touchStart = true;
                        element.style.transform = `scale(${scaleEffect})`;
                        element.style.transition = 'transform 0.1s ease';
                    });

                    element.addEventListener('touchend', () => {
                        if (touchStart) {
                            setTimeout(() => {
                                element.style.transform = '';
                                element.style.transition = '';
                            }, 100);
                        }
                        touchStart = false;
                    });

                    element.addEventListener('touchcancel', () => {
                        element.style.transform = '';
                        element.style.transition = '';
                        touchStart = false;
                    });
                });
            };

            addTouchFeedback('.btn', 0.95);
            addTouchFeedback('.nav-link', 0.98);
            addTouchFeedback('.dropdown-item', 0.98);
            addTouchFeedback('.multi-select-option', 0.98);
            addTouchFeedback('.suggestion-item', 0.98);
        }
    }

    // Enhanced form validation
    setupFormValidation() {
        document.querySelectorAll('form').forEach(form => {
            const validateField = (field) => {
                const value = field.value.trim();
                const rules = this.getValidationRules(field);
                const errors = [];

                // Required validation
                if (rules.required && !value) {
                    errors.push('Bu alan zorunludur');
                }

                // Length validation
                if (value && rules.minLength && value.length < rules.minLength) {
                    errors.push(`En az ${rules.minLength} karakter olmalıdır`);
                }

                if (value && rules.maxLength && value.length > rules.maxLength) {
                    errors.push(`En fazla ${rules.maxLength} karakter olmalıdır`);
                }

                // Email validation
                if (value && rules.email && !this.isValidEmail(value)) {
                    errors.push('Geçerli bir email adresi giriniz');
                }

                // Number validation
                if (value && rules.number && isNaN(value)) {
                    errors.push('Geçerli bir sayı giriniz');
                }

                // Custom pattern validation
                if (value && rules.pattern && !rules.pattern.test(value)) {
                    errors.push(rules.patternMessage || 'Geçersiz format');
                }

                return errors;
            };

            const showValidation = (field, errors) => {
                const container = field.closest('.form-floating') || field.parentElement;
                let feedback = container.querySelector('.invalid-feedback');

                if (errors.length > 0) {
                    field.classList.add('is-invalid');
                    field.classList.remove('is-valid');

                    if (!feedback) {
                        feedback = document.createElement('div');
                        feedback.className = 'invalid-feedback';
                        container.appendChild(feedback);
                    }
                    feedback.textContent = errors[0];
                } else {
                    field.classList.remove('is-invalid');
                    field.classList.add('is-valid');

                    if (feedback) {
                        feedback.remove();
                    }
                }
            };

            // Real-time validation
            form.querySelectorAll('input, select, textarea').forEach(field => {
                field.addEventListener('blur', () => {
                    const errors = validateField(field);
                    showValidation(field, errors);
                });

                field.addEventListener('input', () => {
                    if (field.classList.contains('is-invalid')) {
                        const errors = validateField(field);
                        showValidation(field, errors);
                    }
                });
            });

            // Form submission validation
            form.addEventListener('submit', (e) => {
                let hasErrors = false;
                const fields = form.querySelectorAll('input, select, textarea');

                fields.forEach(field => {
                    const errors = validateField(field);
                    showValidation(field, errors);

                    if (errors.length > 0) {
                        hasErrors = true;
                    }
                });

                if (hasErrors) {
                    e.preventDefault();

                    // Scroll to first error
                    const firstError = form.querySelector('.is-invalid');
                    if (firstError) {
                        firstError.scrollIntoView({
                            behavior: 'smooth',
                            block: 'center'
                        });
                        firstError.focus();
                    }

                    // Show toast notification
                    this.showToast('Lütfen form hatalarını düzeltin', 'error');
                }
            });
        });
    }

    // Get validation rules from field attributes
    getValidationRules(field) {
        return {
            required: field.hasAttribute('required'),
            minLength: field.getAttribute('minlength'),
            maxLength: field.getAttribute('maxlength'),
            email: field.type === 'email',
            number: field.type === 'number',
            pattern: field.pattern ? new RegExp(field.pattern) : null,
            patternMessage: field.getAttribute('data-pattern-message')
        };
    }

    // Email validation
    isValidEmail(email) {
        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        return emailRegex.test(email);
    }

    // File size formatting
    formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    // Toast notifications
    showToast(message, type = 'info', duration = 5000) {
        const toastContainer = document.getElementById('toast-container') || this.createToastContainer();

        const toast = document.createElement('div');
        toast.className = `toast-notification toast-${type}`;
        toast.innerHTML = `
            <div class="toast-content">
                <i class="bi bi-${this.getToastIcon(type)}"></i>
                <span>${message}</span>
                <button type="button" class="toast-close" onclick="this.parentElement.parentElement.remove()">
                    <i class="bi bi-x"></i>
                </button>
            </div>
        `;

        toastContainer.appendChild(toast);

        // Auto remove
        setTimeout(() => {
            if (toast.parentElement) {
                toast.remove();
            }
        }, duration);

        return toast;
    }

    createToastContainer() {
        const container = document.createElement('div');
        container.id = 'toast-container';
        container.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            z-index: 9999;
            max-width: 400px;
        `;
        document.body.appendChild(container);
        return container;
    }

    getToastIcon(type) {
        const icons = {
            success: 'check-circle',
            error: 'exclamation-circle',
            warning: 'exclamation-triangle',
            info: 'info-circle'
        };
        return icons[type] || icons.info;
    }

    // Form auto-save functionality
    enableAutoSave(formSelector, key) {
        const form = document.querySelector(formSelector);
        if (!form) return;

        const saveData = () => {
            const formData = new FormData(form);
            const data = {};
            for (let [key, value] of formData.entries()) {
                data[key] = value;
            }
            localStorage.setItem(`autosave_${key}`, JSON.stringify(data));
        };

        const loadData = () => {
            const saved = localStorage.getItem(`autosave_${key}`);
            if (saved) {
                const data = JSON.parse(saved);
                Object.entries(data).forEach(([name, value]) => {
                    const field = form.querySelector(`[name="${name}"]`);
                    if (field && field.type !== 'password') {
                        field.value = value;
                    }
                });
            }
        };

        const clearSaved = () => {
            localStorage.removeItem(`autosave_${key}`);
        };

        // Load saved data on init
        loadData();

        // Save on input
        form.addEventListener('input', debounce(saveData, 1000));

        // Clear on successful submit
        form.addEventListener('submit', () => {
            setTimeout(clearSaved, 1000);
        });
    }
}

// Utility function for debouncing
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// PWA utilities for mobile experience
class PWAUtils {
    constructor() {
        this.init();
    }

    init() {
        this.setupInstallPrompt();
        this.setupOfflineSupport();
        this.setupNetworkStatus();
    }

    setupInstallPrompt() {
        let deferredPrompt;

        window.addEventListener('beforeinstallprompt', (e) => {
            e.preventDefault();
            deferredPrompt = e;
            this.showInstallButton();
        });

        window.addEventListener('appinstalled', () => {
            this.hideInstallButton();
            console.log('PWA was installed');
        });
    }

    showInstallButton() {
        let installBtn = document.getElementById('pwa-install-btn');
        if (!installBtn) {
            installBtn = document.createElement('button');
            installBtn.id = 'pwa-install-btn';
            installBtn.className = 'btn btn-primary position-fixed';
            installBtn.style.cssText = 'bottom: 20px; right: 20px; z-index: 1000;';
            installBtn.innerHTML = '<i class="bi bi-download"></i> Uygulamayı Yükle';
            document.body.appendChild(installBtn);
        }

        installBtn.addEventListener('click', async () => {
            const promptEvent = window.deferredPrompt;
            if (!promptEvent) return;

            promptEvent.prompt();
            const result = await promptEvent.userChoice;

            if (result.outcome === 'accepted') {
                this.hideInstallButton();
            }
        });

        installBtn.style.display = 'block';
    }

    hideInstallButton() {
        const installBtn = document.getElementById('pwa-install-btn');
        if (installBtn) {
            installBtn.style.display = 'none';
        }
    }

    setupOfflineSupport() {
        window.addEventListener('online', () => {
            this.showNetworkStatus('Bağlantı yeniden kuruldu', 'success');
        });

        window.addEventListener('offline', () => {
            this.showNetworkStatus('İnternet bağlantısı yok', 'warning');
        });
    }

    setupNetworkStatus() {
        if (!navigator.onLine) {
            this.showNetworkStatus('İnternet bağlantısı yok', 'warning');
        }
    }

    showNetworkStatus(message, type) {
        const mobileFormUtils = new MobileFormUtils();
        mobileFormUtils.showToast(message, type, 3000);
    }
}

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    new MobileFormUtils();
    new PWAUtils();
});

// Export for use in other scripts
window.MobileFormUtils = MobileFormUtils;
window.PWAUtils = PWAUtils;