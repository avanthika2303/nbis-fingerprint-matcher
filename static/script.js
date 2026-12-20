/**
 * FINGERPRINT MATCHER - FRONTEND CONTROLLER
 * Handles drag-and-drop file uploads, image previews, client-side validation,
 * AJAX comparison to NBIS tools, scan animations, and result rendering.
 */

document.addEventListener('DOMContentLoaded', () => {
    // Elements: Reference
    const refInput = document.getElementById('refInput');
    const refDropzone = document.getElementById('refDropzone');
    const refEmptyState = document.getElementById('refEmptyState');
    const refPreviewContainer = document.getElementById('refPreviewContainer');
    const refPreviewImg = document.getElementById('refPreviewImg');
    const refFileName = document.getElementById('refFileName');
    const refFileSize = document.getElementById('refFileSize');
    const refClearBtn = document.getElementById('refClearBtn');
    const refCard = document.getElementById('referenceCard');

    // Elements: Probe
    const probeInput = document.getElementById('probeInput');
    const probeDropzone = document.getElementById('probeDropzone');
    const probeEmptyState = document.getElementById('probeEmptyState');
    const probePreviewContainer = document.getElementById('probePreviewContainer');
    const probePreviewImg = document.getElementById('probePreviewImg');
    const probeFileName = document.getElementById('probeFileName');
    const probeFileSize = document.getElementById('probeFileSize');
    const probeClearBtn = document.getElementById('probeClearBtn');
    const probeCard = document.getElementById('probeCard');

    // Controls & Actions
    const compareForm = document.getElementById('compareForm');
    const compareBtn = document.getElementById('compareBtn');
    const btnSpinner = document.getElementById('btnSpinner');
    const btnIcon = document.getElementById('btnIcon');
    const btnText = document.getElementById('btnText');
    const processingStatus = document.getElementById('processingStatus');
    const processingStepText = document.getElementById('processingStepText');

    // Error Alert Banner
    const errorBanner = document.getElementById('errorBanner');
    const errorMessage = document.getElementById('errorMessage');
    const closeErrorBtn = document.getElementById('closeErrorBtn');

    // Results Card
    const resultsSection = document.getElementById('resultsSection');
    const decisionBadge = document.getElementById('decisionBadge');
    const decisionText = document.getElementById('decisionText');
    const decisionIconMatch = document.getElementById('decisionIconMatch');
    const decisionIconNoMatch = document.getElementById('decisionIconNoMatch');
    const scoreValue = document.getElementById('scoreValue');
    const thresholdValue = document.getElementById('thresholdValue');
    const refMinutiaeCount = document.getElementById('refMinutiaeCount');
    const probeMinutiaeCount = document.getElementById('probeMinutiaeCount');
    const resetBtn = document.getElementById('resetBtn');

    // Diagnostics Modal
    const nbisStatusBadge = document.getElementById('nbisStatusBadge');
    const toolsModal = document.getElementById('toolsModal');
    const closeModalBtn = document.getElementById('closeModalBtn');

    // Allowed extensions
    const ALLOWED_EXTENSIONS = ['png', 'jpg', 'jpeg', 'bmp', 'wsq'];
    const MAX_FILE_SIZE = 16 * 1024 * 1024; // 16 MB

    // Local file cache
    let selectedRefFile = null;
    let selectedProbeFile = null;

    /* ==========================================================================
       Utility Functions
       ========================================================================== */

    function formatBytes(bytes) {
        if (!bytes || bytes === 0) return '0 KB';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
    }

    function getExtension(filename) {
        if (!filename || !filename.includes('.')) return '';
        return filename.split('.').pop().toLowerCase();
    }

    function showError(msg) {
        errorMessage.textContent = msg;
        errorBanner.style.display = 'flex';
        errorBanner.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }

    function hideError() {
        errorBanner.style.display = 'none';
        errorMessage.textContent = '';
    }

    function updateCompareButtonState() {
        const canCompare = selectedRefFile !== null && selectedProbeFile !== null;
        compareBtn.disabled = !canCompare;
    }

    /* ==========================================================================
       File Handling & Preview Logic
       ========================================================================== */

    function handleFileSelection(file, isReference) {
        hideError();

        if (!file) return;

        // Validation: File size
        if (file.size > MAX_FILE_SIZE) {
            showError(`The file "${file.name}" exceeds the 16MB limit (${formatBytes(file.size)}).`);
            return;
        }

        // Validation: Extension
        const ext = getExtension(file.name);
        if (!ALLOWED_EXTENSIONS.includes(ext)) {
            showError(
                `Unsupported format for "${file.name}". Allowed types: PNG, JPG, JPEG, BMP, WSQ.`
            );
            return;
        }

        if (isReference) {
            selectedRefFile = file;
            displayPreview(file, refPreviewContainer, refEmptyState, refPreviewImg, refFileName, refFileSize);
        } else {
            selectedProbeFile = file;
            displayPreview(file, probePreviewContainer, probeEmptyState, probePreviewImg, probeFileName, probeFileSize);
        }

        updateCompareButtonState();
    }

    function displayPreview(file, previewContainer, emptyState, imgElement, nameElement, sizeElement) {
        nameElement.textContent = file.name;
        sizeElement.textContent = formatBytes(file.size);

        const ext = getExtension(file.name);

        if (ext === 'wsq') {
            // WSQ is a raw wavelet compressed format browsers cannot render directly
            // Show custom SVG placeholder
            imgElement.src = 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 24 24" fill="none" stroke="%2300f0ff" stroke-width="1.5"><path d="M12 10a2 2 0 0 0-2 2c0 1.02-.1 2.51-.26 4"/><path d="M14 13.12c0 2.38 0 6.38-1 8.88"/><path d="M17.29 21.02c.12-.6.43-2.3.5-3.02"/><path d="M2 12a10 10 0 0 1 18-6"/><path d="M2 16h.01"/><path d="M21.8 16c.2-2 .131-5.354 0-6"/><path d="M5 19.5C5.5 18 6 15 6 12a6 6 0 0 1 .34-2"/><path d="M8.65 22c.21-.66.45-1.32.57-2"/><path d="M9 6.8a6 6 0 0 1 9 5.2v2"/></svg>';
            emptyState.style.display = 'none';
            previewContainer.style.display = 'flex';
        } else {
            // Standard image format: use FileReader
            const reader = new FileReader();
            reader.onload = (e) => {
                imgElement.src = e.target.result;
                emptyState.style.display = 'none';
                previewContainer.style.display = 'flex';
            };
            reader.readAsDataURL(file);
        }
    }

    function clearSlot(isReference) {
        if (isReference) {
            selectedRefFile = null;
            refInput.value = '';
            refPreviewImg.src = '';
            refPreviewContainer.style.display = 'none';
            refEmptyState.style.display = 'flex';
        } else {
            selectedProbeFile = null;
            probeInput.value = '';
            probePreviewImg.src = '';
            probePreviewContainer.style.display = 'none';
            probeEmptyState.style.display = 'flex';
        }
        updateCompareButtonState();
    }

    /* ==========================================================================
       Dropzone Event Listeners (Drag & Drop + Click)
       ========================================================================== */

    function setupDropzone(dropzone, input, isReference) {
        dropzone.addEventListener('click', (e) => {
            // Prevent opening file picker if clicked on clear button
            if (e.target.closest('.btn-clear')) return;
            input.click();
        });

        dropzone.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                input.click();
            }
        });

        input.addEventListener('change', (e) => {
            if (e.target.files && e.target.files[0]) {
                handleFileSelection(e.target.files[0], isReference);
            }
        });

        // Drag & Drop
        ['dragenter', 'dragover'].forEach(eventName => {
            dropzone.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropzone.classList.add('drag-active');
            });
        });

        ['dragleave', 'drop'].forEach(eventName => {
            dropzone.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropzone.classList.remove('drag-active');
            });
        });

        dropzone.addEventListener('drop', (e) => {
            if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
                handleFileSelection(e.dataTransfer.files[0], isReference);
            }
        });
    }

    setupDropzone(refDropzone, refInput, true);
    setupDropzone(probeDropzone, probeInput, false);

    refClearBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        clearSlot(true);
    });

    probeClearBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        clearSlot(false);
    });

    closeErrorBtn.addEventListener('click', hideError);

    /* ==========================================================================
       Comparison Submission & API Interaction
       ========================================================================== */

    compareForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        hideError();

        if (!selectedRefFile || !selectedProbeFile) {
            showError('Please select both a Reference fingerprint and a Fingerprint to Verify.');
            return;
        }

        // Set UI to loading state
        setLoadingState(true);
        resultsSection.style.display = 'none';

        // Prepare FormData
        const formData = new FormData();
        formData.append('reference', selectedRefFile);
        formData.append('probe', selectedProbeFile);

        try {
            // Update status text
            processingStepText.textContent = 'Extracting minutiae with NBIS MINDTCT...';

            const response = await fetch('/compare', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();

            if (!response.ok || !data.success) {
                const errMsg = data.error || `Server responded with HTTP error ${response.status}.`;
                showError(errMsg);
                return;
            }

            // Successfully received match results
            displayResults(data);

        } catch (err) {
            console.error('Comparison error:', err);
            showError(
                'Network or connection error. Please verify the Flask server is running and try again.'
            );
        } finally {
            setLoadingState(false);
        }
    });

    function setLoadingState(isLoading) {
        if (isLoading) {
            compareBtn.disabled = true;
            btnSpinner.style.display = 'inline-block';
            btnIcon.style.display = 'none';
            btnText.textContent = 'PROCESSING...';
            processingStatus.style.display = 'flex';

            // Start scanline micro-animations
            refPreviewContainer.classList.add('scanning');
            probePreviewContainer.classList.add('scanning');
        } else {
            updateCompareButtonState();
            btnSpinner.style.display = 'none';
            btnIcon.style.display = 'inline-block';
            btnText.textContent = 'COMPARE FINGERPRINTS';
            processingStatus.style.display = 'none';

            // Stop scanline micro-animations
            refPreviewContainer.classList.remove('scanning');
            probePreviewContainer.classList.remove('scanning');
        }
    }

    function displayResults(result) {
        const score = result.score;
        const threshold = result.threshold;
        const isMatch = result.decision === 'MATCH';

        // Animate or set Score
        scoreValue.textContent = score;
        thresholdValue.textContent = threshold;

        // Minutiae counts if available
        if (result.details) {
            refMinutiaeCount.textContent = result.details.reference_minutiae ?? '--';
            probeMinutiaeCount.textContent = result.details.probe_minutiae ?? '--';
        } else {
            refMinutiaeCount.textContent = '--';
            probeMinutiaeCount.textContent = '--';
        }

        // Decision styling
        decisionText.textContent = result.decision;

        if (isMatch) {
            decisionBadge.className = 'decision-banner decision-match';
            decisionIconMatch.style.display = 'block';
            decisionIconNoMatch.style.display = 'none';
        } else {
            decisionBadge.className = 'decision-banner decision-no-match';
            decisionIconMatch.style.display = 'none';
            decisionIconNoMatch.style.display = 'block';
        }

        // Reveal results card
        resultsSection.style.display = 'flex';
        resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    /* ==========================================================================
       Reset / Compare Another Pair
       ========================================================================== */

    resetBtn.addEventListener('click', () => {
        clearSlot(true);
        clearSlot(false);
        resultsSection.style.display = 'none';
        hideError();
        window.scrollTo({ top: 0, behavior: 'smooth' });
    });

    /* ==========================================================================
       Diagnostics Modal Handling
       ========================================================================== */

    if (nbisStatusBadge && toolsModal) {
        nbisStatusBadge.addEventListener('click', () => {
            toolsModal.showModal();
        });

        closeModalBtn.addEventListener('click', () => {
            toolsModal.close();
        });

        toolsModal.addEventListener('click', (e) => {
            const rect = toolsModal.getBoundingClientRect();
            const isInDialog = (
                rect.top <= e.clientY &&
                e.clientY <= rect.top + rect.height &&
                rect.left <= e.clientX &&
                e.clientX <= rect.left + rect.width
            );
            if (!isInDialog) {
                toolsModal.close();
            }
        });
    }
});
