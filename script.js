// 游戏配置
const GRID_SIZE = 8;

// 内置方块形状字典（由块形.json生成）
const BLOCK_SHAPE_DICT = { "1111001": { "shape": [[1]], "color": "c4" }, "1122003": { "shape": [[1, 1]], "color": "c2" }, "1212003": { "shape": [[1], [1]], "color": "c3" }, "1222009": { "shape": [[1, 0], [0, 1]], "color": "c6" }, "1222006": { "shape": [[0, 1], [1, 0]], "color": "c3" }, "1133007": { "shape": [[1, 1, 1]], "color": "c2" }, "1313007": { "shape": [[1], [1], [1]], "color": "c4" }, "1223007": { "shape": [[0, 1], [1, 1]], "color": "c3" }, "1223013": { "shape": [[1, 1], [0, 1]], "color": "c2" }, "1223014": { "shape": [[1, 1], [1, 0]], "color": "c3" }, "1223011": { "shape": [[1, 0], [1, 1]], "color": "c7" }, "1224015": { "shape": [[1, 1], [1, 1]], "color": "c3" }, "1234058": { "shape": [[1, 1, 1], [0, 1, 0]], "color": "c1" }, "1324046": { "shape": [[1, 0], [1, 1], [1, 0]], "color": "c4" }, "1234023": { "shape": [[0, 1, 0], [1, 1, 1]], "color": "c1" }, "1324029": { "shape": [[0, 1], [1, 1], [0, 1]], "color": "c1" }, "1234015": { "shape": [[0, 0, 1], [1, 1, 1]], "color": "c7" }, "1324053": { "shape": [[1, 1], [0, 1], [0, 1]], "color": "c4" }, "1234060": { "shape": [[1, 1, 1], [1, 0, 0]], "color": "c3" }, "1324043": { "shape": [[1, 0], [1, 0], [1, 1]], "color": "c1" }, "1234039": { "shape": [[1, 0, 0], [1, 1, 1]], "color": "c3" }, "1324023": { "shape": [[0, 1], [0, 1], [1, 1]], "color": "c2" }, "1234057": { "shape": [[1, 1, 1], [0, 0, 1]], "color": "c7" }, "1324058": { "shape": [[1, 1], [1, 0], [1, 0]], "color": "c2" }, "1234030": { "shape": [[0, 1, 1], [1, 1, 0]], "color": "c1" }, "1234051": { "shape": [[1, 1, 0], [0, 1, 1]], "color": "c1" }, "1324045": { "shape": [[1, 0], [1, 1], [0, 1]], "color": "c3" }, "1324030": { "shape": [[0, 1], [1, 1], [1, 0]], "color": "c2" }, "1333273": { "shape": [[1, 0, 0], [0, 1, 0], [0, 0, 1]], "color": "c5" }, "1333084": { "shape": [[0, 0, 1], [0, 1, 0], [1, 0, 0]], "color": "c5" }, "1144015": { "shape": [[1, 1, 1, 1]], "color": "c6" }, "1414015": { "shape": [[1], [1], [1], [1]], "color": "c2" }, "1326063": { "shape": [[1, 1], [1, 1], [1, 1]], "color": "c5" }, "1236063": { "shape": [[1, 1, 1], [1, 1, 1]], "color": "c4" }, "1155031": { "shape": [[1, 1, 1, 1, 1]], "color": "c4" }, "1515031": { "shape": [[1], [1], [1], [1], [1]], "color": "c1" }, "1335079": { "shape": [[0, 0, 1], [0, 0, 1], [1, 1, 1]], "color": "c5" }, "1335457": { "shape": [[1, 1, 1], [0, 0, 1], [0, 0, 1]], "color": "c5" }, "1335484": { "shape": [[1, 1, 1], [1, 0, 0], [1, 0, 0]], "color": "c4" }, "1335295": { "shape": [[1, 0, 0], [1, 0, 0], [1, 1, 1]], "color": "c4" }, "1339511": { "shape": [[1, 1, 1], [1, 1, 1], [1, 1, 1]], "color": "c6" } };

// 关卡数据由 levels-data.js 内置，LEVELS_DATA 已在外部声明

class Game {
    constructor() {
        this.grid = Array(GRID_SIZE).fill().map(() => Array(GRID_SIZE).fill(null));
        this.score = 0;
        this.bestScore = localStorage.getItem('blockBlastBest') || 0;
        this.dockBlocks = [null, null, null]; // The 3 usable blocks
        this.isGameOver = false;

        this.ui = {
            // Level Popup Elements
            levelCloseBtn: document.getElementById('level-close-btn'),
            levelPlayBtn: document.getElementById('level-play-btn'),
            levelTitle: document.getElementById('level-title'),
            levelIcon: document.getElementById('level-mode-icon'),

            // Game Screen
            gameScreen: document.getElementById('game-screen'),
            backBtn: document.getElementById('game-back-btn'),
            headerTree: document.getElementById('header-tree'),
            grid: document.getElementById('grid-container'),
            dock: document.getElementById('block-dock'),

            // Tree Mode UI (V3 Simplified IDs)
            growthFill: document.getElementById('growth-fill'),
            bucketCount: document.getElementById('bucket-count-display'),
            cashReward: document.getElementById('cash-reward'),
            bonusReward: document.getElementById('bonus-reward'),
            bonusContainer: document.getElementById('bonus-container'),
            gameTimer: document.getElementById('game-timer'),
            growthTip: document.getElementById('growth-tip'),

            // Modal
            gameOverModal: document.getElementById('game-over-modal'),
            finalScore: document.getElementById('final-score'),
            restartBtn: document.getElementById('restart-btn'),

            // Screens
            homeScreen: document.getElementById('home-screen'),
            levelScreen: document.getElementById('level-screen'),

            // Mode Cards
            modeCards: document.querySelectorAll('.mode-card')
        };

        this.currentMode = null;
        this.init();
    }

    showGameOver(reason = "GAME OVER") {
        this.isGameOver = true;
        this.stopTimer();
        this.ui.finalScore.innerText = this.currentMode === 'tree' ?
            `获得奖励: $${(this.cash + this.bonus).toFixed(1)}` :
            this.score;
        this.ui.gameOverModal.querySelector('h2').innerText = reason;
        this.ui.gameOverModal.classList.remove('hidden');
    }

    init() {
        if (this.ui.bestScore) this.ui.bestScore.innerText = this.bestScore;
        this.attachGlobalInputListeners();

        this.ui.backBtn.addEventListener('click', () => {
            this.stopTimer();
            this.ui.gameScreen.classList.add('hidden');
            this.ui.homeScreen.classList.remove('hidden');
        });

        this.ui.levelCloseBtn.addEventListener('click', () => {
            this.ui.levelScreen.classList.add('hidden');
        });

        this.ui.levelPlayBtn.addEventListener('click', () => {
            this.startGame();
        });

        this.ui.restartBtn.addEventListener('click', () => {
            this.restart();
        });

        this.ui.modeCards.forEach(card => {
            card.addEventListener('click', () => {
                const mode = card.dataset.mode;
                this.currentMode = mode;
                this.ui.levelTitle.innerText = card.querySelector('h2').innerText;
                this.ui.levelIcon.innerText = card.querySelector('.icon').innerText;
                this.ui.levelScreen.classList.remove('hidden');
            });
        });
    }

    backToHome() {
        this.ui.gameScreen.classList.add('hidden');
        this.ui.homeScreen.classList.remove('hidden');
    }

    showLevelPopup(mode) {
        this.currentMode = mode;
        this.ui.levelScreen.classList.remove('hidden', 'theme-mole', 'theme-knit', 'theme-tree', 'theme-flower');
        this.ui.levelScreen.classList.add(`theme-${mode}`);

        // Update content based on mode
        const modeData = {
            'mole': { title: 'Level 1', icon: '🐹' },
            'knit': { title: 'Level 1', icon: '🧶' },
            'tree': { title: 'Level 1', icon: '🌲' },
            'flower': { title: 'Level 1', icon: '🌸' }
        };

        const data = modeData[mode] || modeData['mole'];
        this.ui.levelTitle.innerText = data.title;
        this.ui.levelIcon.innerText = data.icon;

        this.ui.levelScreen.classList.remove('hidden');
    }

    startGame() {
        this.ui.levelScreen.classList.add('hidden');
        this.ui.homeScreen.classList.add('hidden');
        this.ui.gameScreen.classList.remove('hidden');

        // Show Header if it's tree mode
        if (this.currentMode === 'tree') {
            this.ui.headerTree.classList.remove('hidden');
        } else {
            this.ui.headerTree.classList.add('hidden');
        }

        // Force layout recalc
        this.ui.gameScreen.offsetHeight;

        // Initialize Game Logic with slight delay to ensure container has size
        setTimeout(() => {
            this.restart();
        }, 50);
    }

    restart() {
        this.grid = Array(GRID_SIZE).fill().map(() => Array(GRID_SIZE).fill(null));
        this.score = 0;
        this.isGameOver = false;
        this.ui.gameOverModal.classList.add('hidden');
        this.updateScore(0);

        // Tree Mode Reset
        this.buckets = 0;
        this.cash = 0;
        this.bonus = 0;
        this.isGoalReached = false;

        if (this.currentMode === 'tree') {
            this.startTimer(180); // 3 minutes
        }

        this.updateGrowthBar();

        // 关卡初始化
        this.dockBlocks = [null, null, null];
        this.blockSeqIndex = 0;

        // 选择当前关卡
        this.currentLevel = null;
        if (LEVELS_DATA && LEVELS_DATA.length > 0) {
            // 若无关卡索引则从0开始
            if (this.levelIndex === undefined) this.levelIndex = 0;
            this.currentLevel = LEVELS_DATA[this.levelIndex % LEVELS_DATA.length];

            // 解析 grid（每行一个8位整数的位图）
            if (this.currentLevel.grid) {
                const ig = this.currentLevel.grid;
                for (let r = 0; r < 8; r++) {
                    let rowVal = ig[r] || 0;
                    for (let c = 0; c < 8; c++) {
                        if ((rowVal >> (7 - c)) & 1) {
                            this.grid[r][c] = { color: 'c7', hasBucket: false };
                        }
                    }
                }
            }
        }

        this.renderGrid();
        this.spawnBlocks();
    }

    renderGrid() {
        this.ui.grid.innerHTML = '';
        for (let r = 0; r < 8; r++) {
            for (let c = 0; c < 8; c++) {
                const cell = document.createElement('div');
                cell.classList.add('cell');
                cell.dataset.row = r;
                cell.dataset.col = c;
                const cellData = this.grid[r][c];

                if (cellData) {
                    const colorClass = typeof cellData === 'string' ? cellData : cellData.color;
                    cell.classList.add('filled', colorClass);

                    if (cellData.hasBucket) {
                        const bucket = document.createElement('span');
                        bucket.classList.add('cell-bucket');
                        bucket.innerText = '🪣';
                        cell.appendChild(bucket);
                    }
                }
                this.ui.grid.appendChild(cell);
            }
        }
    }

    spawnBlocks() {
        this.dockBlocks = [this.getNextBlock(), this.getNextBlock(), this.getNextBlock()];
        this.renderDock();
        if (this.checkGameOver()) {
            this.showGameOver();
        }
    }

    getNextBlock() {
        // 优先从关卡 seq 按序取块
        if (this.currentLevel && this.currentLevel.seq) {
            const seq = this.currentLevel.seq;
            if (this.blockSeqIndex < seq.length) {
                const blockId = seq[this.blockSeqIndex++];
                const template = BLOCK_SHAPE_DICT[blockId];
                if (template) {
                    const block = JSON.parse(JSON.stringify(template));
                    block.id = blockId;
                    return this._applyTreeMode(block);
                }
            } else {
                // 本关 sequence 用完 → 进入下一关（关卡循环）
                this.levelIndex = (this.levelIndex + 1) % LEVELS_DATA.length;
                this.currentLevel = LEVELS_DATA[this.levelIndex];
                this.blockSeqIndex = 0;
                return this.getNextBlock();
            }
        }
        // 兜底：随机从内置字典取块
        const keys = Object.keys(BLOCK_SHAPE_DICT);
        const key = keys[Math.floor(Math.random() * keys.length)];
        const block = JSON.parse(JSON.stringify(BLOCK_SHAPE_DICT[key]));
        block.id = key;
        return this._applyTreeMode(block);
    }

    _applyTreeMode(block) {
        if (this.currentMode === 'tree') {
            block.shape = block.shape.map(row => row.map(cell => {
                if (cell === 1 && Math.random() < 0.2) {
                    return { filled: 1, hasBucket: true };
                }
                return cell === 1 ? { filled: 1, hasBucket: false } : 0;
            }));
        }
        return block;
    }

    renderDock() {
        console.log("Rendering dock...");
        this.ui.dock.innerHTML = '';
        this.dockBlocks.forEach((block, index) => {
            const container = document.createElement('div');
            container.classList.add('block-preview');

            if (block) {
                console.log(`Rendering block ${index}:`, block);
                const shapeEl = this.createMiniGrid(block, false);
                container.appendChild(shapeEl);

                // Touch/Mouse Start Logic
                const startHandler = (e) => this.handleDragStart(e, block, index, shapeEl);
                container.addEventListener('mousedown', startHandler);
                container.addEventListener('touchstart', startHandler, { passive: false });
            } else {
                console.log(`Block ${index} is null`);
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
        wrapper.style.gridTemplateRows = `repeat(${rows}, auto)`;
        wrapper.style.gridTemplateColumns = `repeat(${cols}, auto)`;

        // If it's a drag proxy, we want it to look exactly like on the grid
        // The CSS handles size mapping. Proxy cells are 40px, dock cells are small.

        for (let r = 0; r < rows; r++) {
            for (let c = 0; c < cols; c++) {
                const cell = document.createElement('div');
                cell.classList.add('mini-cell');
                const cellData = shape[r][c];
                const isFilled = typeof cellData === 'object' ? cellData.filled : cellData;

                if (isFilled) {
                    cell.classList.add('filled', block.color);
                    cell.style.opacity = '1';

                    if (cellData.hasBucket) {
                        const bucket = document.createElement('span');
                        bucket.classList.add('cell-bucket');
                        bucket.innerText = '🪣';
                        cell.appendChild(bucket);
                    }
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
        const DRAG_OFFSET_Y = 80; // Finger is 80px below the block

        const moveProxy = (x, y) => {
            proxy.style.left = x + 'px';
            proxy.style.top = (y - DRAG_OFFSET_Y) + 'px';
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

            // Magnetic Snapping Logic
            const checkX = moveTouch.clientX;
            const checkY = moveTouch.clientY - DRAG_OFFSET_Y;

            this.clearHighlights();
            const placement = this.findNearestValidPlacement(block.shape, checkX, checkY);

            if (placement) {
                this.highlightPlacement(block.shape, placement.startR, placement.startC, block.color);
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
            const checkX = endTouch.clientX;
            const checkY = endTouch.clientY - DRAG_OFFSET_Y;

            this.clearHighlights();

            const placement = this.findNearestValidPlacement(block.shape, checkX, checkY);

            if (placement) {
                this.placeBlock(block, placement.startR, placement.startC);
                this.dockBlocks[index] = null; // Remove from dock
                this.renderDock();

                // Refill dock if empty
                if (this.dockBlocks.every(b => b === null)) {
                    this.spawnBlocks();
                } else {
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

        // Lenient snapping: Allow being slightly outside (e.g., 20px) and clamp to edge
        const margin = 30;

        if (x < rect.left - margin || x > rect.right + margin ||
            y < rect.top - margin || y > rect.bottom + margin) {
            return { row: null, col: null };
        }

        // Clamp coordinates to grid area
        const clampedX = Math.max(rect.left, Math.min(rect.right - 1, x));
        const clampedY = Math.max(rect.top, Math.min(rect.bottom - 1, y));

        // Each cell is (total width - gaps) / 8?
        // Easier: check elementFromPoint, but that might hit the proxy.
        // Math approach:
        const col = Math.floor(((clampedX - rect.left) / rect.width) * GRID_SIZE);
        const row = Math.floor(((clampedY - rect.top) / rect.height) * GRID_SIZE);

        return { row, col };
    }

    canPlace(shape, startR, startC) {
        for (let r = 0; r < shape.length; r++) {
            for (let c = 0; c < shape[0].length; c++) {
                const cellData = shape[r][c];
                const isFilled = typeof cellData === 'object' ? cellData.filled : cellData;

                if (isFilled) {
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
        this.clearHighlights();

        // 1. Highlight block cells with Ghost effect
        for (let r = 0; r < shape.length; r++) {
            for (let c = 0; c < shape[0].length; c++) {
                const cellData = shape[r][c];
                const isFilled = typeof cellData === 'object' ? cellData.filled : cellData;
                if (isFilled) {
                    const gridR = startR + r;
                    const gridC = startC + c;
                    if (gridR >= 0 && gridR < GRID_SIZE && gridC >= 0 && gridC < GRID_SIZE) {
                        const cell = this.ui.grid.children[gridR * GRID_SIZE + gridC];
                        cell.classList.add('placement-ghost', colorClass);
                    }
                }
            }
        }

        // 2. Identify and highlight full lines (Keep previous logic but updated style)
        const rowsToHighlight = [];
        const colsToHighlight = [];

        // Check Rows
        for (let r = 0; r < GRID_SIZE; r++) {
            let isFull = true;
            for (let c = 0; c < GRID_SIZE; c++) {
                // If it's already filled OR it will be filled by this placement ghost
                const blockR = r - startR;
                const blockC = c - startC;
                const inBlockPos = (blockR >= 0 && blockR < shape.length && blockC >= 0 && blockC < shape[0].length);
                const cellData = inBlockPos ? shape[blockR][blockC] : 0;
                const inBlock = typeof cellData === 'object' ? cellData.filled : cellData;

                if (!this.grid[r][c] && !inBlock) {
                    isFull = false;
                    break;
                }
            }
            if (isFull) rowsToHighlight.push(r);
        }

        // Check Cols
        for (let c = 0; c < GRID_SIZE; c++) {
            let isFull = true;
            for (let r = 0; r < GRID_SIZE; r++) {
                const blockR = r - startR;
                const blockC = c - startC;
                const inBlockPos = (blockR >= 0 && blockR < shape.length && blockC >= 0 && blockC < shape[0].length);
                const cellData = inBlockPos ? shape[blockR][blockC] : 0;
                const inBlock = typeof cellData === 'object' ? cellData.filled : cellData;

                if (!this.grid[r][c] && !inBlock) {
                    isFull = false;
                    break;
                }
            }
            if (isFull) colsToHighlight.push(c);
        }

        // Apply highlights
        rowsToHighlight.forEach(r => {
            for (let c = 0; c < GRID_SIZE; c++) {
                this.ui.grid.children[r * GRID_SIZE + c].classList.add('highlight-line');
            }
        });
        colsToHighlight.forEach(c => {
            for (let r = 0; r < GRID_SIZE; r++) {
                this.ui.grid.children[r * GRID_SIZE + c].classList.add('highlight-line');
            }
        });
    }

    clearHighlights() {
        Array.from(this.ui.grid.children).forEach((cell, i) => {
            const r = Math.floor(i / GRID_SIZE);
            const c = i % GRID_SIZE;

            // 1. Remove preview specific classes
            cell.classList.remove('highlight-line', 'placement-ghost');

            // 2. Restore/Cleanup color classes based on grid state
            const cellData = this.grid[r][c];
            if (cellData) {
                // If it's a real block, ensure it HAS its color class and no ghosting
                const colorClass = typeof cellData === 'string' ? cellData : cellData.color;
                // Only add if missing to avoid unnecessary DOM thrashing
                if (!cell.classList.contains(colorClass)) {
                    cell.classList.add(colorClass);
                }
            } else {
                // If it's empty, remove all color classes (prevents ghost leak)
                cell.classList.remove('c1', 'c2', 'c3', 'c4', 'c5', 'c6', 'c7');
                // Also reset inline styles if any (legacy fallback)
                cell.style.backgroundColor = '';
                cell.style.boxShadow = '';
            }
        });
    }

    findNearestValidPlacement(shape, touchX, touchY) {
        const rect = this.ui.grid.getBoundingClientRect();
        const cellSize = rect.width / GRID_SIZE;

        // Allowed threshold for snapping (approx 1.2 cells distance)
        const threshold = cellSize * 1.2;

        let bestPos = { row: null, col: null, dist: Infinity };

        // We only scan a small area around the finger for performance, or scan whole grid since it's only 8x8
        for (let r = -shape.length; r < GRID_SIZE; r++) {
            for (let c = -shape[0].length; c < GRID_SIZE; c++) {
                if (this.canPlace(shape, r, c)) {
                    // Center of this shape implementation on grid
                    const shapeCenterX = rect.left + (c + shape[0].length / 2) * cellSize;
                    const shapeCenterY = rect.top + (r + shape.length / 2) * cellSize;

                    const dist = Math.hypot(touchX - shapeCenterX, touchY - shapeCenterY);
                    if (dist < threshold && dist < bestPos.dist) {
                        bestPos = { row: r, col: c, dist: dist };
                    }
                }
            }
        }

        return bestPos.row !== null ? { startR: bestPos.row, startC: bestPos.col } : null;
    }

    placeBlock(block, startR, startC) {
        const shape = block.shape;
        // 1. Update Data
        for (let r = 0; r < shape.length; r++) {
            for (let c = 0; c < shape[0].length; c++) {
                const cellData = shape[r][c];
                const isFilled = typeof cellData === 'object' ? cellData.filled : cellData;
                if (isFilled) {
                    this.grid[startR + r][startC + c] = {
                        color: block.color,
                        hasBucket: cellData.hasBucket || false
                    };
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

        // Update Data after animation delays
        setTimeout(() => {
            const cellsToClear = new Set();
            rowsToClear.forEach(r => {
                for (let c = 0; c < GRID_SIZE; c++) cellsToClear.add(`${r},${c}`);
            });
            colsToClear.forEach(c => {
                for (let r = 0; r < GRID_SIZE; r++) cellsToClear.add(`${r},${c}`);
            });

            cellsToClear.forEach(pos => {
                const [r, c] = pos.split(',').map(Number);
                const cell = this.grid[r][c];
                if (cell && cell.hasBucket) {
                    if (this.currentMode === 'tree') {
                        this.spawnFlyingBucket(r * GRID_SIZE + c);
                    } else {
                        this.collectBucket();
                    }
                }
                this.grid[r][c] = null;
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
        if (this.ui.currentScore) this.ui.currentScore.innerText = this.score;
        if (this.score > this.bestScore) {
            this.bestScore = this.score;
            if (this.ui.bestScore) this.ui.bestScore.innerText = this.bestScore;
            localStorage.setItem('blockBlastBest', this.bestScore);
        }
    }

    collectBucket() {
        if (this.currentMode !== 'tree' || this.isGameOver) return;
        this.buckets++;

        // Reward Logic
        if (this.buckets === 10) {
            this.cash += 0.3;
        } else if (this.buckets === 25) {
            this.cash += 0.7; // Total $1.0
        } else if (this.buckets === 50) {
            this.bonus += this.cash; // Double!
            this.isGoalReached = true;
            this.showGrowthPopup("奖励翻倍！🎉");
            this.showGoalReachedPrompt();
        }

        this.updateGrowthBar();
    }

    spawnFlyingBucket(cellIndex) {
        const cell = this.ui.grid.children[cellIndex];
        const rect = cell.getBoundingClientRect();
        const target = document.querySelector('.bucket-pill .icon') || this.ui.bucketCount;
        const targetRect = target.getBoundingClientRect();

        const flying = document.createElement('div');
        flying.className = 'flying-bucket';
        flying.innerText = '🪣';
        flying.style.left = `${rect.left + rect.width / 2 - 15}px`;
        flying.style.top = `${rect.top + rect.height / 2 - 15}px`;
        document.body.appendChild(flying);

        // Calculate translate delta
        const dx = (targetRect.left + targetRect.width / 2) - (rect.left + rect.width / 2);
        const dy = (targetRect.top + targetRect.height / 2) - (rect.top + rect.height / 2);

        // Trigger animation
        requestAnimationFrame(() => {
            flying.style.setProperty('--tx', `${dx}px`);
            flying.style.setProperty('--ty', `${dy}px`);
            flying.classList.add('animating');
        });

        // Collect and cleanup
        setTimeout(() => {
            this.collectBucket();
            flying.remove();

            // Subtle pulse on target
            if (target) {
                target.style.transform = 'scale(1.2)';
                setTimeout(() => target.style.transform = 'scale(1)', 200);
            }
        }, 600);
    }

    updateGrowthBar() {
        if (this.currentMode !== 'tree') return;
        this.ui.bucketCount.innerText = `${this.buckets}/50`;

        // Progress bar percentage (cap at 50 buckets)
        const progress = Math.min((this.buckets / 50) * 100, 100);
        this.ui.growthFill.style.width = `${progress}%`;

        this.ui.cashReward.innerText = this.cash.toFixed(1);
        this.ui.bonusReward.innerText = this.bonus.toFixed(1);

        if (this.bonus > 0) {
            this.ui.bonusContainer.classList.remove('hidden');
        } else {
            this.ui.bonusContainer.classList.add('hidden');
        }
    }

    startTimer(seconds) {
        if (this.timerInterval) clearInterval(this.timerInterval);
        this.timeLeft = seconds;
        this.updateTimerDisplay();

        this.timerInterval = setInterval(() => {
            if (this.isGameOver) return;
            this.timeLeft--;
            this.updateTimerDisplay();

            if (this.timeLeft <= 0) {
                this.stopTimer();
                this.showGameOver("Time's Up!");
            }
        }, 1000);
    }

    stopTimer() {
        if (this.timerInterval) clearInterval(this.timerInterval);
    }

    updateTimerDisplay() {
        if (!this.ui.gameTimer) return;
        const mins = Math.floor(this.timeLeft / 60);
        const secs = this.timeLeft % 60;
        this.ui.gameTimer.innerText = `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;

        if (this.timeLeft <= 10) {
            this.ui.gameTimer.style.color = '#ff5252'; // Red warning
        } else {
            this.ui.gameTimer.style.color = '#ffeb3b';
        }
    }

    showGrowthPopup(text) {
        const tip = this.ui.growthTip;
        if (!tip) return;
        tip.innerText = text;
        tip.classList.remove('hidden');

        // Re-trigger animation
        tip.style.animation = 'none';
        tip.offsetHeight; // trigger reflow
        tip.style.animation = null;

        setTimeout(() => tip.classList.add('hidden'), 2000);
    }

    showGoalReachedPrompt() {
        // Simple overlay/prompt to tell player they won but can continue
        // We can reuse the game over modal structure but with different text
        this.ui.finalScore.innerText = `你已让树木长成！获得 $${(this.cash + this.bonus).toFixed(1)} 奖励！`;
        this.ui.gameOverModal.querySelector('h2').innerText = "目标达成！";
        this.ui.restartBtn.innerText = "继续挑战";

        const originalRestart = this.ui.restartBtn.onclick;
        this.ui.restartBtn.onclick = () => {
            this.ui.gameOverModal.classList.add('hidden');
            // Restore original text and handler
            this.ui.gameOverModal.querySelector('h2').innerText = "GAME OVER";
            this.ui.restartBtn.innerText = "Play Again";
            this.ui.restartBtn.onclick = originalRestart;
        };

        this.ui.gameOverModal.classList.remove('hidden');
    }

    checkGrowthStages() {
        // Stage 1: 10 Buckets -> +$0.3
        if (this.buckets === 10) {
            this.reward += 0.3;
            this.triggerGrowthEffect('Stage 1: Growing! 🌱 -> 🌳');
        }
        // Stage 2: 25 Buckets -> +$0.7
        if (this.buckets === 25) {
            this.reward += 0.7;
            this.triggerGrowthEffect('Stage 2: Big Tree! 🌳');
        }
        // Stage 3: 50 Buckets -> Final Reward * 2
        if (this.buckets === 50) {
            this.reward *= 2;
            this.triggerGrowthEffect('Stage 3: Blossoming! 🌸✨');
        }
        this.updateGrowthBar();
    }

    triggerGrowthEffect(msg) {
        console.log(msg);
        // Simple scale effect on tree fill
        this.ui.growthFill.style.transform = 'scale(1.1)';
        setTimeout(() => {
            this.ui.growthFill.style.transform = 'scale(1)';
        }, 300);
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
