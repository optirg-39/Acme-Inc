// State management
let currentPage = 1;
let pageSize = 20;
let totalProducts = 0;
let filters = {
    search: '',
    sku: '',
    name: '',
    active: ''
};
let currentEditingId = null;
let bulkDeleteEventSource = null;
let bulkDeleteTaskId = null;

// DOM Elements
const productsTableBody = document.getElementById('productsTableBody');
const loadingState = document.getElementById('loadingState');
const emptyState = document.getElementById('emptyState');
const totalCount = document.getElementById('totalCount');
const paginationInfo = document.getElementById('paginationInfo');
const pageNumbers = document.getElementById('pageNumbers');
const prevBtn = document.getElementById('prevBtn');
const nextBtn = document.getElementById('nextBtn');
const pageSizeSelect = document.getElementById('pageSizeSelect');

// Filter elements
const searchInput = document.getElementById('searchInput');
const skuFilter = document.getElementById('skuFilter');
const nameFilter = document.getElementById('nameFilter');
const statusFilter = document.getElementById('statusFilter');
const clearFiltersBtn = document.getElementById('clearFiltersBtn');

// Modal elements
const productModal = document.getElementById('productModal');
const deleteModal = document.getElementById('deleteModal');
const bulkDeleteModal = document.getElementById('bulkDeleteModal');
const bulkDeleteProgressModal = document.getElementById('bulkDeleteProgressModal');
const productForm = document.getElementById('productForm');
const modalTitle = document.getElementById('modalTitle');
const modalSubmitBtn = document.getElementById('modalSubmitBtn');

// Toast
const toast = document.getElementById('toast');

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    loadProducts();
    setupEventListeners();
});

// Setup event listeners
function setupEventListeners() {
    // Create button
    document.getElementById('createBtn').addEventListener('click', () => openCreateModal());
    
    // Bulk delete button
    document.getElementById('bulkDeleteBtn').addEventListener('click', () => openBulkDeleteModal());
    
    // Modal controls
    document.getElementById('modalCloseBtn').addEventListener('click', closeProductModal);
    document.getElementById('modalCancelBtn').addEventListener('click', closeProductModal);
    document.getElementById('deleteModalCloseBtn').addEventListener('click', closeDeleteModal);
    document.getElementById('deleteModalCancelBtn').addEventListener('click', closeDeleteModal);
    document.getElementById('bulkDeleteModalCloseBtn').addEventListener('click', closeBulkDeleteModal);
    document.getElementById('bulkDeleteModalCancelBtn').addEventListener('click', closeBulkDeleteModal);
    document.getElementById('progressModalCloseBtn').addEventListener('click', closeProgressModal);
    
    // Form submit
    productForm.addEventListener('submit', handleFormSubmit);
    
    // Delete confirm
    document.getElementById('deleteModalConfirmBtn').addEventListener('click', confirmDelete);
    document.getElementById('bulkDeleteModalConfirmBtn').addEventListener('click', confirmBulkDelete);
    
    // Bulk delete confirmation input
    document.getElementById('bulkDeleteConfirmInput').addEventListener('input', (e) => {
        const confirmBtn = document.getElementById('bulkDeleteModalConfirmBtn');
        confirmBtn.disabled = e.target.value !== 'DELETE ALL';
    });
    
    // Filters with debounce
    searchInput.addEventListener('input', debounce(() => {
        filters.search = searchInput.value;
        currentPage = 1;
        loadProducts();
    }, 500));
    
    skuFilter.addEventListener('input', debounce(() => {
        filters.sku = skuFilter.value;
        currentPage = 1;
        loadProducts();
    }, 500));
    
    nameFilter.addEventListener('input', debounce(() => {
        filters.name = nameFilter.value;
        currentPage = 1;
        loadProducts();
    }, 500));
    
    statusFilter.addEventListener('change', () => {
        filters.active = statusFilter.value;
        currentPage = 1;
        loadProducts();
    });
    
    clearFiltersBtn.addEventListener('click', clearFilters);
    
    // Pagination
    prevBtn.addEventListener('click', () => {
        if (currentPage > 1) {
            currentPage--;
            loadProducts();
        }
    });
    
    nextBtn.addEventListener('click', () => {
        const totalPages = Math.ceil(totalProducts / pageSize);
        if (currentPage < totalPages) {
            currentPage++;
            loadProducts();
        }
    });
    
    pageSizeSelect.addEventListener('change', () => {
        pageSize = parseInt(pageSizeSelect.value);
        currentPage = 1;
        loadProducts();
    });
    
    // Close modal on background click
    productModal.addEventListener('click', (e) => {
        if (e.target === productModal) closeProductModal();
    });
    
    deleteModal.addEventListener('click', (e) => {
        if (e.target === deleteModal) closeDeleteModal();
    });
    
    bulkDeleteModal.addEventListener('click', (e) => {
        if (e.target === bulkDeleteModal) closeBulkDeleteModal();
    });
}

// Load products from API
async function loadProducts() {
    try {
        showLoading();
        
        // Build query parameters
        const params = new URLSearchParams({
            page: currentPage,
            page_size: pageSize
        });
        
        if (filters.search) params.append('search', filters.search);
        if (filters.sku) params.append('sku', filters.sku);
        if (filters.name) params.append('name', filters.name);
        if (filters.active !== '') params.append('active', filters.active);
        
        const response = await fetch(`/products?${params}`);
        
        if (!response.ok) {
            throw new Error('Failed to load products');
        }
        
        const data = await response.json();
        
        totalProducts = data.total;
        renderProducts(data.products);
        updatePagination(data);
        updateTotalCount();
        
    } catch (error) {
        console.error('Error loading products:', error);
        showToast('Failed to load products', 'error');
        showEmpty();
    }
}

// Render products in table
function renderProducts(products) {
    hideLoading();
    
    if (products.length === 0) {
        showEmpty();
        return;
    }
    
    hideEmpty();
    
    productsTableBody.innerHTML = products.map(product => `
        <tr>
            <td>${product.id}</td>
            <td><code>${escapeHtml(product.sku)}</code></td>
            <td><strong>${escapeHtml(product.name)}</strong></td>
            <td>${escapeHtml(product.description || '-')}</td>
            <td>
                <span class="status-badge ${product.active ? 'status-active' : 'status-inactive'}">
                    ${product.active ? '✓ Active' : '✗ Inactive'}
                </span>
            </td>
            <td>
                <div class="actions-cell">
                    <button class="action-btn edit" onclick="openEditModal(${product.id})">
                        ✏️ Edit
                    </button>
                    <button class="action-btn delete" onclick="openDeleteModal(${product.id}, '${escapeHtml(product.name)}')">
                        🗑️ Delete
                    </button>
                </div>
            </td>
        </tr>
    `).join('');
}

// Update pagination controls
function updatePagination(data) {
    const totalPages = data.total_pages;
    
    // Update pagination info
    const start = (currentPage - 1) * pageSize + 1;
    const end = Math.min(currentPage * pageSize, totalProducts);
    paginationInfo.textContent = `Showing ${start}-${end} of ${totalProducts} products`;
    
    // Enable/disable navigation buttons
    prevBtn.disabled = currentPage === 1;
    nextBtn.disabled = currentPage === totalPages || totalPages === 0;
    
    // Render page numbers
    pageNumbers.innerHTML = '';
    
    if (totalPages <= 7) {
        // Show all pages if 7 or fewer
        for (let i = 1; i <= totalPages; i++) {
            pageNumbers.appendChild(createPageButton(i));
        }
    } else {
        // Show first, last, current and surrounding pages
        pageNumbers.appendChild(createPageButton(1));
        
        if (currentPage > 3) {
            pageNumbers.appendChild(createEllipsis());
        }
        
        for (let i = Math.max(2, currentPage - 1); i <= Math.min(totalPages - 1, currentPage + 1); i++) {
            pageNumbers.appendChild(createPageButton(i));
        }
        
        if (currentPage < totalPages - 2) {
            pageNumbers.appendChild(createEllipsis());
        }
        
        pageNumbers.appendChild(createPageButton(totalPages));
    }
}

// Create page button
function createPageButton(pageNum) {
    const button = document.createElement('button');
    button.className = `page-number ${pageNum === currentPage ? 'active' : ''}`;
    button.textContent = pageNum;
    button.addEventListener('click', () => {
        currentPage = pageNum;
        loadProducts();
    });
    return button;
}

// Create ellipsis
function createEllipsis() {
    const span = document.createElement('span');
    span.textContent = '...';
    span.style.padding = '0 0.5rem';
    return span;
}

// Update total count display
function updateTotalCount() {
    totalCount.textContent = `${totalProducts} total products`;
}

// Open create modal
function openCreateModal() {
    currentEditingId = null;
    modalTitle.textContent = 'Create Product';
    modalSubmitBtn.textContent = 'Create Product';
    productForm.reset();
    document.getElementById('productActive').checked = true;
    productModal.classList.add('show');
}

// Open edit modal
async function openEditModal(id) {
    try {
        const response = await fetch(`/products/${id}`);
        
        if (!response.ok) {
            throw new Error('Failed to load product');
        }
        
        const product = await response.json();
        
        currentEditingId = id;
        modalTitle.textContent = 'Edit Product';
        modalSubmitBtn.textContent = 'Update Product';
        
        document.getElementById('productName').value = product.name;
        document.getElementById('productSku').value = product.sku;
        document.getElementById('productDescription').value = product.description || '';
        document.getElementById('productActive').checked = product.active;
        
        productModal.classList.add('show');
        
    } catch (error) {
        console.error('Error loading product:', error);
        showToast('Failed to load product details', 'error');
    }
}

// Close product modal
function closeProductModal() {
    productModal.classList.remove('show');
    productForm.reset();
    currentEditingId = null;
}

// Handle form submit
async function handleFormSubmit(e) {
    e.preventDefault();
    
    const formData = {
        name: document.getElementById('productName').value.trim(),
        sku: document.getElementById('productSku').value.trim().toLowerCase(),
        description: document.getElementById('productDescription').value.trim() || null,
        active: document.getElementById('productActive').checked
    };
    
    try {
        modalSubmitBtn.disabled = true;
        modalSubmitBtn.textContent = 'Saving...';
        
        const url = currentEditingId ? `/products/${currentEditingId}` : '/products';
        const method = currentEditingId ? 'PUT' : 'POST';
        
        const response = await fetch(url, {
            method: method,
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(formData)
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Failed to save product');
        }
        
        showToast(
            currentEditingId ? 'Product updated successfully' : 'Product created successfully',
            'success'
        );
        
        closeProductModal();
        loadProducts();
        
    } catch (error) {
        console.error('Error saving product:', error);
        showToast(error.message, 'error');
    } finally {
        modalSubmitBtn.disabled = false;
        modalSubmitBtn.textContent = currentEditingId ? 'Update Product' : 'Create Product';
    }
}

// Open delete modal
function openDeleteModal(id, name) {
    currentEditingId = id;
    document.getElementById('deleteProductInfo').textContent = `Product: ${name}`;
    deleteModal.classList.add('show');
}

// Close delete modal
function closeDeleteModal() {
    deleteModal.classList.remove('show');
    currentEditingId = null;
}

// Confirm delete
async function confirmDelete() {
    if (!currentEditingId) return;
    
    try {
        const deleteBtn = document.getElementById('deleteModalConfirmBtn');
        deleteBtn.disabled = true;
        deleteBtn.textContent = 'Deleting...';
        
        const response = await fetch(`/products/${currentEditingId}`, {
            method: 'DELETE'
        });
        
        if (!response.ok) {
            throw new Error('Failed to delete product');
        }
        
        showToast('Product deleted successfully', 'success');
        closeDeleteModal();
        
        // If current page becomes empty, go to previous page
        if (productsTableBody.children.length === 1 && currentPage > 1) {
            currentPage--;
        }
        
        loadProducts();
        
    } catch (error) {
        console.error('Error deleting product:', error);
        showToast('Failed to delete product', 'error');
    } finally {
        const deleteBtn = document.getElementById('deleteModalConfirmBtn');
        deleteBtn.disabled = false;
        deleteBtn.textContent = 'Delete';
    }
}

// Clear all filters
function clearFilters() {
    searchInput.value = '';
    skuFilter.value = '';
    nameFilter.value = '';
    statusFilter.value = '';
    
    filters = {
        search: '',
        sku: '',
        name: '',
        active: ''
    };
    
    currentPage = 1;
    loadProducts();
}

// Show toast notification
function showToast(message, type = 'info') {
    toast.textContent = message;
    toast.className = `toast ${type} show`;
    
    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

// Loading states
function showLoading() {
    loadingState.style.display = 'flex';
    productsTableBody.innerHTML = '';
    emptyState.style.display = 'none';
}

function hideLoading() {
    loadingState.style.display = 'none';
}

function showEmpty() {
    emptyState.style.display = 'flex';
    productsTableBody.innerHTML = '';
}

function hideEmpty() {
    emptyState.style.display = 'none';
}

// Bulk Delete Functions
function openBulkDeleteModal() {
    const count = totalProducts;
    if (count === 0) {
        showToast('No products to delete', 'info');
        return;
    }
    
    document.getElementById('bulkDeleteCount').textContent = `Total products to delete: ${count}`;
    document.getElementById('bulkDeleteConfirmInput').value = '';
    document.getElementById('bulkDeleteModalConfirmBtn').disabled = true;
    bulkDeleteModal.classList.add('show');
}

function closeBulkDeleteModal() {
    bulkDeleteModal.classList.remove('show');
    document.getElementById('bulkDeleteConfirmInput').value = '';
}

async function confirmBulkDelete() {
    try {
        const confirmBtn = document.getElementById('bulkDeleteModalConfirmBtn');
        confirmBtn.disabled = true;
        confirmBtn.textContent = 'Starting...';
        
        // Start bulk delete task
        const response = await fetch('/products/bulk-delete', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Failed to start bulk delete');
        }
        
        const data = await response.json();
        bulkDeleteTaskId = data.task_id;
        
        // Close confirmation modal and open progress modal
        closeBulkDeleteModal();
        openProgressModal();
        
        // Start listening to SSE
        startBulkDeleteStream(bulkDeleteTaskId);
        
    } catch (error) {
        console.error('Error starting bulk delete:', error);
        showToast(error.message, 'error');
        
        const confirmBtn = document.getElementById('bulkDeleteModalConfirmBtn');
        confirmBtn.disabled = false;
        confirmBtn.textContent = 'Delete All Products';
    }
}

function openProgressModal() {
    document.getElementById('progressModalTitle').textContent = 'Deleting Products...';
    document.getElementById('progressFill').style.width = '0%';
    document.getElementById('progressText').textContent = '0%';
    document.getElementById('progressStatus').textContent = 'Initializing...';
    document.getElementById('progressCounts').textContent = '';
    document.getElementById('progressBatches').textContent = '';
    document.getElementById('progressTime').textContent = '';
    document.getElementById('progressError').style.display = 'none';
    document.getElementById('progressSuccess').style.display = 'none';
    document.getElementById('progressModalCloseBtn').disabled = true;
    bulkDeleteProgressModal.classList.add('show');
}

function closeProgressModal() {
    bulkDeleteProgressModal.classList.remove('show');
    
    // Close SSE connection if still open
    if (bulkDeleteEventSource) {
        bulkDeleteEventSource.close();
        bulkDeleteEventSource = null;
    }
    
    // Reload products
    loadProducts();
}

function startBulkDeleteStream(taskId) {
    // Close existing connection if any
    if (bulkDeleteEventSource) {
        bulkDeleteEventSource.close();
    }
    
    // Create new SSE connection
    bulkDeleteEventSource = new EventSource(`/products/bulk-delete/stream/${taskId}`);
    
    bulkDeleteEventSource.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            updateProgressModal(data);
        } catch (error) {
            console.error('Error parsing SSE data:', error);
        }
    };
    
    bulkDeleteEventSource.onerror = (error) => {
        console.error('SSE connection error:', error);
        bulkDeleteEventSource.close();
        bulkDeleteEventSource = null;
        
        // Show error in modal
        document.getElementById('progressError').textContent = 'Connection lost. Please refresh the page to check status.';
        document.getElementById('progressError').style.display = 'block';
        document.getElementById('progressModalCloseBtn').disabled = false;
    };
}

function updateProgressModal(data) {
    const {
        percent = 0,
        status = 'Processing',
        detail = '',
        deleted_count = 0,
        total_count = 0,
        current_batch = 0,
        total_batches = 0,
        estimated_seconds = null
    } = data;
    
    // Update progress bar
    document.getElementById('progressFill').style.width = `${percent}%`;
    document.getElementById('progressText').textContent = `${percent}%`;
    
    // Update status
    document.getElementById('progressStatus').textContent = detail || status;
    
    // Update counts
    if (total_count > 0) {
        document.getElementById('progressCounts').textContent = 
            `Deleted: ${deleted_count.toLocaleString()} / ${total_count.toLocaleString()} products`;
    }
    
    // Update batches
    if (total_batches > 0) {
        document.getElementById('progressBatches').textContent = 
            `Batch: ${current_batch} / ${total_batches}`;
    }
    
    // Update estimated time
    if (estimated_seconds !== null && estimated_seconds > 0) {
        const minutes = Math.floor(estimated_seconds / 60);
        const seconds = estimated_seconds % 60;
        document.getElementById('progressTime').textContent = 
            `Estimated time remaining: ${minutes}m ${seconds}s`;
    } else {
        document.getElementById('progressTime').textContent = '';
    }
    
    // Handle completion or failure
    if (status === 'Completed') {
        document.getElementById('progressModalTitle').textContent = '✅ Deletion Complete';
        document.getElementById('progressSuccess').textContent = 
            `Successfully deleted ${deleted_count.toLocaleString()} products!`;
        document.getElementById('progressSuccess').style.display = 'block';
        document.getElementById('progressModalCloseBtn').disabled = false;
        
        // Close SSE connection
        if (bulkDeleteEventSource) {
            bulkDeleteEventSource.close();
            bulkDeleteEventSource = null;
        }
        
        showToast('All products deleted successfully', 'success');
    } else if (status === 'Failed') {
        document.getElementById('progressModalTitle').textContent = '❌ Deletion Failed';
        document.getElementById('progressError').textContent = detail || 'An error occurred during bulk delete';
        document.getElementById('progressError').style.display = 'block';
        document.getElementById('progressModalCloseBtn').disabled = false;
        
        // Close SSE connection
        if (bulkDeleteEventSource) {
            bulkDeleteEventSource.close();
            bulkDeleteEventSource = null;
        }
        
        showToast('Bulk delete failed', 'error');
    }
}

// Utility functions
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

function escapeHtml(text) {
    if (!text) return '';
    const map = {
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#039;'
    };
    return text.toString().replace(/[&<>"']/g, m => map[m]);
}

// Make functions globally available for inline event handlers
window.openEditModal = openEditModal;
window.openDeleteModal = openDeleteModal;