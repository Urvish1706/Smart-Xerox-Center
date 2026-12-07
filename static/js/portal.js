document.addEventListener('DOMContentLoaded', function () {
    const dropzone = document.getElementById('dropzone');
    const fileInput = document.getElementById('documentUploadInput');
    const previewContainer = document.getElementById('filePreviewContainer');
    const selectedFilesCountEl = document.getElementById('selectedFilesCount');
    const combinedPagesSummaryEl = document.getElementById('combinedPagesSummary');
    const fileItemsList = document.getElementById('fileItemsList');
    const hiddenTotalPages = document.getElementById('hiddenTotalPages');

    // Price Breakdown Elements
    const priceRateEl = document.getElementById('breakdownRate');
    const priceSidesEl = document.getElementById('breakdownSides');
    const priceBaseCostEl = document.getElementById('breakdownBaseCost');
    const priceFinishingCostEl = document.getElementById('breakdownFinishing');
    const priceTaxEl = document.getElementById('breakdownTax');
    const priceTotalEl = document.getElementById('breakdownTotal');
    const stickyTotalEl = document.getElementById('stickyTotalDisplay');

    let detectedPageCount = 1;

    // Dropzone events
    if (dropzone && fileInput) {
        dropzone.addEventListener('click', () => fileInput.click());

        ['dragenter', 'dragover'].forEach(eventName => {
            dropzone.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropzone.classList.add('dragover');
            });
        });

        ['dragleave', 'drop'].forEach(eventName => {
            dropzone.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropzone.classList.remove('dragover');
            });
        });

        dropzone.addEventListener('drop', (e) => {
            if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
                fileInput.files = e.dataTransfer.files;
                handleFilesSelected(fileInput.files);
            }
        });

        fileInput.addEventListener('change', () => {
            if (fileInput.files && fileInput.files.length > 0) {
                handleFilesSelected(fileInput.files);
            }
        });
    }

    function handleFilesSelected(files) {
        if (!files || files.length === 0) return;

        dropzone.classList.add('d-none');
        previewContainer.classList.remove('d-none');
        if (selectedFilesCountEl) selectedFilesCountEl.textContent = `${files.length} File${files.length > 1 ? 's' : ''}`;
        if (combinedPagesSummaryEl) combinedPagesSummaryEl.innerHTML = '<span class="spinner-border spinner-border-sm me-1" role="status"></span> Analyzing documents...';

        // Initial placeholder render while analyzing
        if (fileItemsList) {
            fileItemsList.innerHTML = '';
            Array.from(files).forEach((file, idx) => {
                const itemDiv = document.createElement('div');
                itemDiv.className = 'd-flex align-items-center justify-content-between p-2 rounded-2 bg-white border';
                itemDiv.id = `temp_file_row_${idx}`;
                itemDiv.innerHTML = `
                    <div class="d-flex align-items-center gap-2 text-truncate">
                        <i class="bi bi-file-earmark-text text-primary fs-4"></i>
                        <div class="text-truncate">
                            <div class="fw-semibold text-truncate small" style="max-width: 280px;">${file.name}</div>
                            <small class="text-muted">${(file.size / (1024 * 1024)).toFixed(2)} MB</small>
                        </div>
                    </div>
                    <span class="badge bg-secondary bg-opacity-10 text-secondary small">Detecting...</span>
                `;
                fileItemsList.appendChild(itemDiv);
            });
        }

        // Send AJAX to detect exact page count & preview for all files
        const formData = new FormData();
        Array.from(files).forEach(f => formData.append('document', f));

        const csrfTokenEl = document.querySelector('[name=csrfmiddlewaretoken]');
        const csrfToken = csrfTokenEl ? csrfTokenEl.value : '';

        fetch('/printing/api/detect-document/', {
            method: 'POST',
            headers: {
                'X-CSRFToken': csrfToken
            },
            body: formData
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                detectedPageCount = data.total_pages;
                if (hiddenTotalPages) hiddenTotalPages.value = detectedPageCount;

                if (selectedFilesCountEl) selectedFilesCountEl.textContent = `${data.total_files} File${data.total_files > 1 ? 's' : ''}`;
                if (combinedPagesSummaryEl) {
                    combinedPagesSummaryEl.innerHTML = `<i class="bi bi-check-circle-fill text-success me-1"></i> Total Pages to Print: <b>${detectedPageCount} page${detectedPageCount > 1 ? 's' : ''}</b>`;
                }

                if (fileItemsList && data.files) {
                    fileItemsList.innerHTML = '';
                    data.files.forEach(f => {
                        const itemDiv = document.createElement('div');
                        itemDiv.className = 'd-flex align-items-center justify-content-between p-2 rounded-2 bg-white border';
                        const thumbHtml = f.thumbnail_url 
                            ? `<img src="${f.thumbnail_url}" alt="Preview" class="rounded border" style="width: 36px; height: 48px; object-fit: cover;">`
                            : `<div class="p-2 rounded bg-light text-primary"><i class="bi bi-file-earmark-pdf fs-4"></i></div>`;

                        itemDiv.innerHTML = `
                            <div class="d-flex align-items-center gap-2 text-truncate">
                                ${thumbHtml}
                                <div class="text-truncate">
                                    <div class="fw-semibold text-truncate small" style="max-width: 280px;">${f.filename}</div>
                                    <small class="text-muted">${f.file_size_formatted} | ${f.file_type}</small>
                                </div>
                            </div>
                            <span class="badge bg-success bg-opacity-10 text-success fw-semibold">
                                ${f.page_count} page${f.page_count > 1 ? 's' : ''}
                            </span>
                        `;
                        fileItemsList.appendChild(itemDiv);
                    });
                }

                recalculatePrice();
            } else {
                fallbackPages(files);
            }
        })
        .catch(err => {
            console.error('Page detection error:', err);
            fallbackPages(files);
        });
    }

    function fallbackPages(files) {
        detectedPageCount = files.length;
        if (hiddenTotalPages) hiddenTotalPages.value = detectedPageCount;
        if (combinedPagesSummaryEl) combinedPagesSummaryEl.textContent = `Total Pages: ${detectedPageCount} page(s)`;
        recalculatePrice();
    }

    // Change / Reselect file button
    const changeFileBtn = document.getElementById('changeFileBtn');
    if (changeFileBtn) {
        changeFileBtn.addEventListener('click', () => {
            previewContainer.classList.add('d-none');
            dropzone.classList.remove('d-none');
            fileInput.value = '';
            if (fileItemsList) fileItemsList.innerHTML = '';
        });
    }

    // Toggle custom page range input visibility
    const pageRangeSelect = document.getElementById('id_page_range_type');
    const customRangeDiv = document.getElementById('customRangeDiv');
    if (pageRangeSelect && customRangeDiv) {
        pageRangeSelect.addEventListener('change', function () {
            if (this.value === 'CUSTOM') {
                customRangeDiv.classList.remove('d-none');
            } else {
                customRangeDiv.classList.add('d-none');
            }
            recalculatePrice();
        });
    }

    // Listen to changes on all print configuration inputs
    const optionInputs = [
        'id_paper_size', 'id_color_mode', 'id_print_side', 'id_copies',
        'id_page_range_type', 'id_custom_page_range', 'id_paper_quality',
        'id_binding', 'id_lamination', 'id_is_urgent'
    ];

    optionInputs.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener('change', recalculatePrice);
            if (el.tagName === 'INPUT' && el.type === 'text') {
                el.addEventListener('input', debounce(recalculatePrice, 400));
            }
        }
    });

    function recalculatePrice() {
        const paperSize = document.getElementById('id_paper_size') ? document.getElementById('id_paper_size').value : 1;
        const colorMode = document.getElementById('id_color_mode') ? document.getElementById('id_color_mode').value : 'BW';
        const printSide = document.getElementById('id_print_side') ? document.getElementById('id_print_side').value : 'SINGLE';
        const copies = document.getElementById('id_copies') ? document.getElementById('id_copies').value : 1;
        const pageRangeType = document.getElementById('id_page_range_type') ? document.getElementById('id_page_range_type').value : 'ALL';
        const customRange = document.getElementById('id_custom_page_range') ? document.getElementById('id_custom_page_range').value : '';
        const paperQuality = document.getElementById('id_paper_quality') ? document.getElementById('id_paper_quality').value : '75_GSM';
        const binding = document.getElementById('id_binding') ? document.getElementById('id_binding').value : 'NONE';
        const lamination = document.getElementById('id_lamination') ? document.getElementById('id_lamination').checked : false;
        const isUrgent = document.getElementById('id_is_urgent') ? document.getElementById('id_is_urgent').checked : false;

        const params = new URLSearchParams({
            paper_size: paperSize,
            color_mode: colorMode,
            print_side: printSide,
            total_pages: detectedPageCount,
            page_range_type: pageRangeType,
            custom_page_range: customRange,
            copies: copies,
            paper_quality: paperQuality,
            binding: binding,
            lamination: lamination,
            is_urgent: isUrgent
        });

        fetch(`/printing/api/calculate-price/?${params.toString()}`)
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    const b = data.breakdown;
                    if (priceRateEl) priceRateEl.textContent = `₹${b.rate_per_side.toFixed(2)}`;
                    if (priceSidesEl) priceSidesEl.textContent = `${b.total_sides_all_copies} sides (${b.total_sheets_all_copies} sheets)`;
                    if (priceBaseCostEl) priceBaseCostEl.textContent = `₹${b.base_printing_cost.toFixed(2)}`;

                    const finishingTotal = b.binding_cost + b.lamination_cost + b.urgent_cost + b.paper_quality_cost;
                    if (priceFinishingCostEl) priceFinishingCostEl.textContent = `₹${finishingTotal.toFixed(2)}`;

                    if (priceTaxEl) priceTaxEl.textContent = `₹${b.tax_amount.toFixed(2)}`;
                    if (priceTotalEl) priceTotalEl.textContent = `₹${b.total_price.toFixed(2)}`;
                    if (stickyTotalEl) stickyTotalEl.textContent = `₹${b.total_price.toFixed(2)}`;
                }
            })
            .catch(err => console.error('Price calculation error:', err));
    }

    function debounce(func, wait) {
        let timeout;
        return function (...args) {
            clearTimeout(timeout);
            timeout = setTimeout(() => func.apply(this, args), wait);
        };
    }

    // Initial calculation
    recalculatePrice();
});
