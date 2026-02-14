// Game Configuration
const GRID_SIZE = 8;
const BLOCK_TYPES = [
    // Simple shapes
    { id: '1x1', shape: [[1]], color: 'c1' },
    { id: '2x1', shape: [[1, 1]], color: 'c2' },
    { id: '1x2', shape: [[1], [1]], color: 'c2' },
    { id: '2x2', shape: [[1, 1], [1, 1]], color: 'c3' },
    { id: '3x1', shape: [[1, 1, 1]], color: 'c4' },
    { id: '1x3', shape: [[1], [1], [1]], color: 'c4' },
    
    // L shapes
    { id: 'L2x2_1', shape: [[1, 0], [1, 1]], color: 'c5' },
    { id: 'L2x2_2', shape: [[0, 1], [1, 1]], color: 'c5' },
    { id: 'L2x2_3', shape: [[1, 1], [1, 0]], color: 'c5' },
    { id: 'L2x2_4', shape: [[1, 1], [0, 1]], color: 'c5' },

    // 3x3 L/J
    { id: 'L3x3_1', shape: [[1, 0, 0], [1, 0, 0], [1, 1, 1]], color: 'c6' },
    
    // T shapes
    { id: 'T3x2', shape: [[1, 1, 1], [0, 1, 0]], color: 'c3' },
    
    // Plus
    { id: 'Plus', shape: [[0, 1, 0], [1, 1, 1], [0, 1, 0]], color: 'c2' },
    
    // 4x1, 5x1 
    { id: '4x1', shape: [[1, 1, 1, 1]], color: 'c1' },
    { id: '1x4', shape: [[1], [1], [1], [1]], color: 'c1' },
    { id: '5x1', shape: [[1, 1, 1, 1, 1]], color: 'c6' },
];

class Game {
    constructor() {
        this.grid = Array(GRID_SIZE).fill().map(() => Array(GRID_SIZE).fill(null));
        this.score = 0;
        this.bestScore = localStorage.getItem('blockBlastBest') || 0;
        this.dockBlocks = [null, null, null]; // The 3 usable blocks
        this.isGameOver = false;

        this.ui = {
            grid: document.getElementById('grid-container'),
            dock: document.getElementById('block-dock'),
            score: document.getElementById('current-score'),
            bestScore: document.getElementById('best-score'),
            restartBtn: document.getElementById('restart-btn'),
            gameOverModal: document.getElementById('game-over-modal'),
            finalScore: document.getElementById('final-score')
        };

        this.init();
    }

    init() {
        this.ui.bestScore.innerText = this.bestScore;
        this.ui.restartBtn.addEventListener('click', () => this.restart());
        this.renderGrid();
        this.spawnBlocks();
        this.attachGlobalInputListeners();
    }

    restart() {
        this.grid = Array(GRID_SIZE).fill().map(() => Array(GRID_SIZE).fill(null));
        this.score = 0;
        this.isGameOver = false;
        this.ui.gameOverModal.classList.add('hidden');
        this.updateScore(0);
        this.renderGrid();
        this.spawnBlocks();
    }

    renderGrid() {
        this.ui.grid.innerHTML = '';
        for (let r = 0; r < GRID_SIZE; r++) {
            for (let c = 0; c < GRID_SIZE; c++) {
                const cell = document.createElement('div');
                cell.classList.add('cell');
                cell.dataset.row = r;
                cell.dataset.col = c;
                if (this.grid[r][c]) {
                    cell.classList.add('filled', this.grid[r][c]);
                }
                this.ui.grid.appendChild(cell);
            }
        }
    }

    spawnBlocks() {
        this.dockBlocks = [this.getRandomBlock(), this.getRandomBlock(), this.getRandomBlock()];
        this.renderDock();
        if (this.checkGameOver()) {
            this.showGameOver();
        }
    }

    getRandomBlock() {
        const type = BLOCK_TYPES[Math.floor(Math.random() * BLOCK_TYPES.length)];
        return { ...type }; // Copy
    }

    renderDock() {
        this.ui.dock.innerHTML = '';
        this.dockBlocks.forEach((block, index) => {
            const container = document.createElement('div');
            container.classList.add('block-preview');
            
            if (block) {
                const shapeEl = this.createMiniGrid(block, false);
                container.appendChild(shapeEl);
                
                // Touch/Mouse Start Logic
                const startHandler = (e) => this.handleDragStart(e, block, index, shapeEl);
                container.addEventListener('mousedown', startHandler);
                container.addEventListener('touchstart', startHandler, { passive: false });
            }
            
            this.ui.dock.appendChild(container);
        });
    }

    createMiniGrid(block, isDragProxy = false) {
        const shape = block.shape;
        const rows = shape.length;
        const cols = shape[0].length;
        
        const wrapper = document.createElement('div');
        wrapper.classList.add('mini-grid');
        wrapper.style.gridTemplateRows = `repeat(${rows}, 1fr)`;
        wrapper.style.gridTemplateColumns = `repeat(${cols}, 1fr)`;
        
        // If it's a drag proxy, we want it to look exactly like on the grid
        // The CSS handles size mapping. Proxy cells are 40px, dock cells are small.
        
        for (let r = 0; r < rows; r++) {
            for (let c = 0; c < cols; c++) {
                const cell = document.createElement('div');
                cell.classList.add('mini-cell');
                if (shape[r][c]) {
                    cell.classList.add('filled', block.color);
                    cell.style.opacity = '1';
                } else {
                    cell.style.opacity = '0'; // Invisible placeholders
                }
                wrapper.appendChild(cell);
            }
        }
        return wrapper;
    }

    handleDragStart(e, block, index, originalEl) {
        e.preventDefault();
        
        const touch = e.touches ? e.touches[0] : e;
        
        // Create Drag Proxy
        const proxy = this.createMiniGrid(block, true);
        proxy.classList.add('drag-proxy');
        document.body.appendChild(proxy);
        
        // Initial position
        const moveProxy = (x, y) => {
            proxy.style.left = x + 'px';
            proxy.style.top = y + 'px';
        };
        moveProxy(touch.clientX, touch.clientY);
        
        // Hide original temporarily
        originalEl.style.opacity = '0.3';

        // Offset: Finger should catch the center of the block approximately, 
        // or we allow "offset" where finger is relative to the block.
        // For simplicity, we center the block on the finger (CSS translate -50%).

        const dragMove = (moveEvent) => {
            const moveTouch = moveEvent.touches ? moveEvent.touches[0] : moveEvent;
            moveProxy(moveTouch.clientX, moveTouch.clientY);
            
            // Highlight potential placement?
            const { row, col } = this.getGridCellFromPoint(moveTouch.clientX, moveTouch.clientY);
            // We need to offset row/col based on the shape center vs top-left logic?
            // Actually, let's treat the finger as the "center" of the shape.
            
            this.clearHighlights();
            if (row !== null && col !== null) {
                // Calculate top-left of shape relative to finger
                // shape center is approx: Rows/2, Cols/2
                const startR = row - Math.floor(block.shape.length / 2);
                const startC = col - Math.floor(block.shape[0].length / 2);
                
                if (this.canPlace(block.shape, startR, startC)) {
                    this.highlightPlacement(block.shape, startR, startC, block.color);
                }
            }
        };

        const dragEnd = (endEvent) => {
            document.removeEventListener('mousemove', dragMove);
            document.removeEventListener('mouseup', dragEnd);
            document.removeEventListener('touchmove', dragMove);
            document.removeEventListener('touchend', dragEnd);
            
            proxy.remove();
            originalEl.style.opacity = '1';

            const endTouch = endEvent.changedTouches ? endEvent.changedTouches[0] : endEvent;
            const { row, col } = this.getGridCellFromPoint(endTouch.clientX, endTouch.clientY);
            
            const startR = row - Math.floor(block.shape.length / 2);
            const startC = col - Math.floor(block.shape[0].length / 2);

            this.clearHighlights();

            if (row !== null && col !== null && this.canPlace(block.shape, startR, startC)) {
                this.placeBlock(block.shape, startR, startC, block.color);
                this.dockBlocks[index] = null; // Remove from dock
                this.renderDock();
                
                // Refill dock if empty
                if (this.dockBlocks.every(b => b === null)) {
                    this.spawnBlocks();
                } else {
                    // Check game over only if dock is not empty (still have moves to make?)
                    // Actually, check game over after every placement because existing dock pieces might not fit anymore
                    if (this.checkGameOver()) {
                        this.showGameOver();
                    }
                }
            }
        };

        document.addEventListener('mousemove', dragMove);
        document.addEventListener('mouseup', dragEnd);
        document.addEventListener('touchmove', dragMove, { passive: false });
        document.addEventListener('touchend', dragEnd);
    }

    getGridCellFromPoint(x, y) {
        // Get Grid metrics
        const rect = this.ui.grid.getBoundingClientRect();
        if (x < rect.left || x > rect.right || y < rect.top || y > rect.bottom) {
            return { row: null, col: null };
        }
        
        // Calculate cell
        const relX = x - rect.left;
        const relY = y - rect.top;
        
        // Each cell is (total width - gaps) / 8?
        // Easier: check elementFromPoint, but that might hit the proxy.
        // Math approach:
        const col = Math.floor((relX / rect.width) * GRID_SIZE);
        const row = Math.floor((relY / rect.height) * GRID_SIZE);
        
        return { row, col };
    }

    canPlace(shape, startR, startC) {
        for (let r = 0; r < shape.length; r++) {
            for (let c = 0; c < shape[0].length; c++) {
                if (shape[r][c]) {
                    const gridR = startR + r;
                    const gridC = startC + c;
                    
                    if (gridR < 0 || gridR >= GRID_SIZE || gridC < 0 || gridC >= GRID_SIZE) {
                        return false;
                    }
                    if (this.grid[gridR][gridC]) {
                        return false;
                    }
                }
            }
        }
        return true;
    }

    highlightPlacement(shape, startR, startC, colorClass) {
        for (let r = 0; r < shape.length; r++) {
            for (let c = 0; c < shape[0].length; c++) {
                if (shape[r][c]) {
                    const cell = this.ui.grid.children[(startR + r) * GRID_SIZE + (startC + c)];
                    if (cell) {
                        cell.style.backgroundColor = 'rgba(255,255,255,0.2)';
                        cell.style.boxShadow = 'inset 0 0 5px white';
                    }
                }
            }
        }
    }

    clearHighlights() {
        Array.from(this.ui.grid.children).forEach((cell, i) => {
            const r = Math.floor(i / GRID_SIZE);
            const c = i % GRID_SIZE;
            if (!this.grid[r][c]) {
                cell.style.backgroundColor = 'rgba(255,255,255,0.05)';
                cell.style.boxShadow = 'none';
            }
        });
    }

    placeBlock(shape, startR, startC, color) {
        // 1. Update Data
        for (let r = 0; r < shape.length; r++) {
            for (let c = 0; c < shape[0].length; c++) {
                if (shape[r][c]) {
                    this.grid[startR + r][startC + c] = color;
                }
            }
        }
        
        // 2. Render immediately (to show placement)
        this.renderGrid();
        
        // 3. Check for lines
        this.checkLines();
        
        // 4. Update Score (Basic: 10 per block cell?)
        const blockCells = shape.flat().filter(x => x).length;
        this.updateScore(this.score + blockCells);
    }

    checkLines() {
        let linesCleared = 0;
        const rowsToClear = [];
        const colsToClear = [];

        // Check Rows
        for (let r = 0; r < GRID_SIZE; r++) {
            if (this.grid[r].every(cell => cell !== null)) {
                rowsToClear.push(r);
            }
        }

        // Check Cols
        for (let c = 0; c < GRID_SIZE; c++) {
            if (this.grid.every(row => row[c] !== null)) {
                colsToClear.push(c);
            }
        }

        if (rowsToClear.length === 0 && colsToClear.length === 0) return;

        // Visual Clear Animation
        this.animateClear(rowsToClear, colsToClear);

        // Update Data after animation delays (or instantly if just quick logic)
        // For simplicity: Clear data, then re-render after short delay
        setTimeout(() => {
            rowsToClear.forEach(r => {
                this.grid[r].fill(null);
            });
            colsToClear.forEach(c => {
                for (let r = 0; r < GRID_SIZE; r++) {
                    this.grid[r][c] = null;
                }
            });
            this.renderGrid();
            
            // Scoring for lines
            const totalLines = rowsToClear.length + colsToClear.length;
            // Bonus for multi-line
            const points = totalLines * 100 * totalLines; 
            this.updateScore(this.score + points);
            
        }, 300); // Wait for CSS animation
    }

    animateClear(rows, cols) {
        rows.forEach(r => {
            for (let c = 0; c < GRID_SIZE; c++) {
                const cell = this.ui.grid.children[r * GRID_SIZE + c];
                cell.classList.add('clearing');
            }
        });
        cols.forEach(c => {
            for (let r = 0; r < GRID_SIZE; r++) {
                const cell = this.ui.grid.children[r * GRID_SIZE + c];
                cell.classList.add('clearing');
            }
        });
    }

    updateScore(newScore) {
        this.score = newScore;
        this.ui.score.innerText = this.score;
        if (this.score > this.bestScore) {
            this.bestScore = this.score;
            this.ui.bestScore.innerText = this.bestScore;
            localStorage.setItem('blockBlastBest', this.bestScore);
        }
    }

    checkGameOver() {
        // For each available block in dock, checks if it can be placed ANYWHERE
        const availableBlocks = this.dockBlocks.filter(b => b !== null);
        if (availableBlocks.length === 0) return false;

        for (const block of availableBlocks) {
            if (this.canBlockBePlacedAnywhere(block)) {
                return false; // Found a valid move
            }
        }
        return true; // No valid moves found for ANY available block
    }

    canBlockBePlacedAnywhere(block) {
        const rows = block.shape.length;
        const cols = block.shape[0].length;
        
        for (let r = 0; r <= GRID_SIZE - rows; r++) {
            for (let c = 0; c <= GRID_SIZE - cols; c++) {
                if (this.canPlace(block.shape, r, c)) {
                    return true;
                }
            }
        }
        return false;
    }

    showGameOver() {
        this.isGameOver = true;
        this.ui.finalScore.innerText = this.score;
        this.ui.gameOverModal.classList.remove('hidden');
    }
    
    attachGlobalInputListeners() {
        // Prevent default touch behaviors (scrolling, zooming)
        document.body.addEventListener('touchmove', (e) => {
            if (e.target.closest('.block-preview') || e.target.closest('.game-container')) {
                // e.preventDefault(); // handled in individual handlers
             }
        }, { passive: false });
    }
}

// Start Game
window.onload = () => {
    new Game();
};
