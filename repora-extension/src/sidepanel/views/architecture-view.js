/**
 * Repora Architecture View (v0.2 Enhanced)
 * Visualizes High-Level architectural layers and a powerful, interactive
 * Dependency Graph with:
 * - Topological hierarchical layout (Entry Points -> Logic -> Utils)
 * - Directed curved Bezier edges with arrowheads
 * - Smart noise filtering (Connected Code vs All Files)
 * - Interactive focus & trace mode (Blue outgoing imports, Orange incoming dependents)
 * - Real-time node search and filter chips
 * - Smooth canvas panning, mouse-wheel zooming, and node dragging
 * - Rich Inspector flyout with clickable bidirectional dependency lists
 */

import { getFileIcon } from '../../utils/formatters.js';

export function renderArchitectureView(container, archData, onInspectFile) {
  const graph = archData.graph || {};
  const highLevel = graph.high_level || { layers: [] };
  const rawNodes = graph.file_level?.nodes || [];
  const rawEdges = graph.file_level?.edges || [];

  // Normalize nodes and edges for robust cross-module matching
  const { nodes: allNodes, edges: allEdges, nodeMap } = normalizeGraphData(rawNodes, rawEdges);

  // State
  let activeFilter = 'connected'; // 'connected' | 'all' | 'entry' | 'components'
  let searchQuery = '';
  let focusedNodeId = null;
  let isolatedNodeId = null;

  // Canvas viewport transform
  let zoom = 1.0;
  let panX = 40;
  let panY = 40;
  let isPanning = false;
  let startMouseX = 0;
  let startMouseY = 0;
  let draggedNode = null;
  let dragOffset = { x: 0, y: 0 };

  // Node runtime positions
  let nodePositions = {};

  container.innerHTML = `
    <div class="view-content" style="gap: 10px;">
      <!-- Mode Toggle Header -->
      <div class="arch-controls">
        <div style="display: flex; gap: 4px;">
          <button class="chip active" id="btn-view-graph">Dependency Graph</button>
          <button class="chip" id="btn-view-layers">Architecture Layers</button>
        </div>
        <span class="badge badge-accent" id="arch-stats-badge">
          ${allEdges.length} dependencies · ${allNodes.length} files
        </span>
      </div>

      <!-- File-Level Graph Container (Active by default) -->
      <div id="arch-graph-container" style="display: flex; flex-direction: column; gap: 8px;">
        <!-- Controls & Search Toolbar -->
        <div style="display: flex; flex-direction: column; gap: 6px;">
          <div style="display: flex; align-items: center; justify-content: space-between; gap: 6px;">
            <!-- Filter Chips -->
            <div style="display: flex; gap: 4px; overflow-x: auto;" id="graph-filter-chips">
              <button class="chip active" data-filter="connected" title="Show only modules with active connections">Connected Code</button>
              <button class="chip" data-filter="all" title="Show all files including configs and docs">All Files</button>
              <button class="chip" data-filter="entry" title="Show application entry points & callers">Entry Points</button>
              <button class="chip" data-filter="components" title="Show React/UI components & views">Components</button>
            </div>
            <!-- Canvas Actions -->
            <div style="display: flex; gap: 4px; flex-shrink: 0;">
              <button class="btn btn-secondary btn-sm" id="btn-fit-view" title="Fit graph to canvas" style="padding: 4px 8px; font-size: 11px;">Fit View</button>
              <button class="btn btn-secondary btn-sm" id="btn-zoom-in" title="Zoom in" style="padding: 4px 7px;">➕</button>
              <button class="btn btn-secondary btn-sm" id="btn-zoom-out" title="Zoom out" style="padding: 4px 7px;">➖</button>
              <button class="btn btn-secondary btn-sm" id="btn-zoom-reset" title="Reset view" style="padding: 4px 8px; font-size: 11px;">Reset</button>
            </div>
          </div>

          <!-- Instant Search Box -->
          <div style="position: relative; display: flex; align-items: center;">
            <input type="text" id="graph-search-input" class="search-input" style="padding: 6px 10px; font-size: 11px; width: 100%; font-family: var(--font-mono);" placeholder="Filter or search module (e.g. App, Navbar, Auth)..." />
            <button id="btn-clear-search" class="btn-icon" style="position: absolute; right: 6px; display: none; font-size: 11px; padding: 2px;">✕</button>
          </div>
        </div>

        <!-- SVG Canvas Canvas Frame -->
        <div class="arch-svg-canvas" id="svg-wrapper" style="height: 440px; position: relative; user-select: none;">
          <svg id="arch-svg" width="100%" height="100%">
            <defs>
              <!-- Resting Arrowhead -->
              <marker id="arrow-default" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#94a3b8" />
              </marker>
              <!-- Outgoing (Imports) Active Arrowhead - Blue -->
              <marker id="arrow-outgoing" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#2563eb" />
              </marker>
              <!-- Incoming (Dependents / Blast Radius) Active Arrowhead - Orange -->
              <marker id="arrow-incoming" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#ea580c" />
              </marker>
              <!-- Node Drop Shadow -->
              <filter id="node-shadow" x="-10%" y="-10%" width="130%" height="130%">
                <feDropShadow dx="0" dy="2" stdDeviation="2" flood-opacity="0.08" />
              </filter>
              <filter id="node-active-glow" x="-20%" y="-20%" width="140%" height="140%">
                <feDropShadow dx="0" dy="0" stdDeviation="4" flood-color="#2563eb" flood-opacity="0.35" />
              </filter>
            </defs>
            <g id="svg-viewport">
              <g id="svg-edges-layer"></g>
              <g id="svg-nodes-layer"></g>
            </g>
          </svg>

          <!-- Interactive Legend Bar -->
          <div style="position: absolute; bottom: 8px; left: 8px; right: 8px; pointer-events: none; display: flex; align-items: center; justify-content: space-between; background: rgba(255,255,255,0.85); backdrop-filter: blur(4px); padding: 4px 10px; border-radius: 6px; border: 1px solid var(--border); font-size: 10px;">
            <div style="display: flex; align-items: center; gap: 8px;">
              <span style="display: inline-flex; align-items: center; gap: 4px;">
                <span style="width: 8px; height: 8px; border-radius: 50%; background: #2563eb; display: inline-block;"></span>
                <span>Imports (Outgoing)</span>
              </span>
              <span style="display: inline-flex; align-items: center; gap: 4px;">
                <span style="width: 8px; height: 8px; border-radius: 50%; background: #ea580c; display: inline-block;"></span>
                <span>Dependents (Incoming)</span>
              </span>
              <span style="display: inline-flex; align-items: center; gap: 4px;">
                <span style="width: 8px; height: 8px; border-radius: 50%; background: #eab308; display: inline-block;"></span>
                <span>Entry Points</span>
              </span>
            </div>
            <span style="color: var(--text-muted);">Drag canvas to pan · Scroll to zoom · Click node to inspect</span>
          </div>
        </div>
      </div>

      <!-- High-Level Layers View Container (Hidden by default) -->
      <div id="arch-layers-container" style="display: none; flex-direction: column; gap: 10px;">
        ${highLevel.layers.map(layer => `
          <div class="card" style="padding: 10px 12px;">
            <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px;">
              <span style="font-weight: 700; font-size: 12px; color: var(--text-primary); text-transform: uppercase;">
                ${layer.name}
              </span>
              <span class="badge badge-accent" style="font-size: 10px;">${layer.nodes.length} files</span>
            </div>
            ${layer.nodes.length === 0 
              ? '<span style="font-size: 11px; color: var(--text-muted);">None detected in this tier</span>'
              : `<div style="display: flex; flex-wrap: wrap; gap: 4px;">
                  ${layer.nodes.slice(0, 12).map(n => `
                    <button class="chip arch-node-pill" data-path="${n.path}" style="font-size: 11px; padding: 2px 8px;">
                      ${getFileIcon(n.name)} ${n.name}
                    </button>
                  `).join('')}
                  ${layer.nodes.length > 12 ? `<span style="font-size: 10px; color: var(--text-secondary); align-self: center;">+${layer.nodes.length - 12} more</span>` : ''}
                </div>`
            }
          </div>
        `).join('')}
      </div>

      <!-- Node Inspection Flyout Card / Drawer -->
      <div class="arch-node-flyout" id="node-inspector" style="display: none; border-left: 3px solid var(--accent);">
        <div style="display: flex; align-items: flex-start; justify-content: space-between; gap: 8px;">
          <div>
            <div style="display: flex; align-items: center; gap: 6px;">
              <span id="inspect-file-icon" style="font-size: 14px;">📄</span>
              <h4 id="inspect-file-name" style="font-size: 13px; font-weight: 700; word-break: break-all;">File Details</h4>
            </div>
            <p id="inspect-file-path" style="font-family: var(--font-mono); font-size: 11px; color: var(--text-secondary); margin: 2px 0 6px 0; word-break: break-all;"></p>
          </div>
          <button class="btn-icon" id="btn-close-inspect">✕</button>
        </div>

        <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px;">
          <span class="badge badge-accent" id="inspect-symbols-count">0 symbols</span>
          <span class="badge badge-dep" id="inspect-imports-count" style="background-color: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe;">0 imports</span>
          <span class="badge badge-reverse" id="inspect-dependents-count" style="background-color: #fff7ed; color: #c2410c; border: 1px solid #fed7aa;">0 dependents</span>
        </div>

        <!-- Imports and Dependents Breakdown -->
        <div id="inspect-deps-section" style="display: flex; flex-direction: column; gap: 6px; max-height: 150px; overflow-y: auto; margin-bottom: 10px; font-size: 11px;">
          <!-- Populated dynamically -->
        </div>

        <div style="display: flex; gap: 6px;">
          <button class="btn btn-secondary btn-sm" id="btn-isolate-module" style="font-size: 11px; flex: 1;">🔍 Focus Module</button>
          <button class="btn btn-primary btn-sm" id="btn-inspect-ask" style="font-size: 11px; flex: 1;">Inspect file</button>
          <a class="btn btn-secondary btn-sm" id="btn-inspect-gh" href="#" target="_blank" style="padding: 4px 8px;" title="Open on GitHub">↗️</a>
        </div>
      </div>
    </div>
  `;

  // DOM references
  const btnLayers = container.querySelector('#btn-view-layers');
  const btnGraph = container.querySelector('#btn-view-graph');
  const layersContainer = container.querySelector('#arch-layers-container');
  const graphContainer = container.querySelector('#arch-graph-container');
  const inspector = container.querySelector('#node-inspector');
  const svgWrapper = container.querySelector('#svg-wrapper');
  const svg = container.querySelector('#arch-svg');
  const viewport = container.querySelector('#svg-viewport');
  const edgesLayer = container.querySelector('#svg-edges-layer');
  const nodesLayer = container.querySelector('#svg-nodes-layer');
  const searchInput = container.querySelector('#graph-search-input');
  const clearSearchBtn = container.querySelector('#btn-clear-search');

  // Toggle View
  btnLayers.addEventListener('click', () => {
    btnLayers.classList.add('active');
    btnGraph.classList.remove('active');
    layersContainer.style.display = 'flex';
    graphContainer.style.display = 'none';
  });

  btnGraph.addEventListener('click', () => {
    btnGraph.classList.add('active');
    btnLayers.classList.remove('active');
    layersContainer.style.display = 'none';
    graphContainer.style.display = 'flex';
    requestAnimationFrame(() => updateLayoutAndRender());
  });

  // Layer node click inspection
  container.querySelectorAll('.arch-node-pill').forEach(pill => {
    pill.addEventListener('click', () => {
      const path = pill.getAttribute('data-path');
      const node = nodeMap.get(path);
      if (node) {
        showInspector(node);
        btnGraph.click();
        focusNode(node.id);
      }
    });
  });

  container.querySelector('#btn-close-inspect').addEventListener('click', () => {
    inspector.style.display = 'none';
    clearFocus();
  });

  // Filter chips click
  container.querySelectorAll('#graph-filter-chips .chip').forEach(chip => {
    chip.addEventListener('click', () => {
      container.querySelectorAll('#graph-filter-chips .chip').forEach(c => c.classList.remove('active'));
      chip.classList.add('active');
      activeFilter = chip.getAttribute('data-filter');
      isolatedNodeId = null;
      updateLayoutAndRender();
    });
  });

  // Search input
  searchInput.addEventListener('input', (e) => {
    searchQuery = e.target.value.trim().toLowerCase();
    clearSearchBtn.style.display = searchQuery ? 'block' : 'none';
    updateHighlightState();
  });

  clearSearchBtn.addEventListener('click', () => {
    searchInput.value = '';
    searchQuery = '';
    clearSearchBtn.style.display = 'none';
    updateHighlightState();
  });

  // Zoom controls
  container.querySelector('#btn-zoom-in')?.addEventListener('click', () => {
    zoomAt(svgWrapper.clientWidth / 2, svgWrapper.clientHeight / 2, 1.25);
  });
  container.querySelector('#btn-zoom-out')?.addEventListener('click', () => {
    zoomAt(svgWrapper.clientWidth / 2, svgWrapper.clientHeight / 2, 0.8);
  });
  container.querySelector('#btn-zoom-reset')?.addEventListener('click', () => {
    zoom = 1.0;
    panX = 40;
    panY = 40;
    isolatedNodeId = null;
    focusedNodeId = null;
    updateViewportTransform();
    updateHighlightState();
  });
  container.querySelector('#btn-fit-view')?.addEventListener('click', () => {
    fitGraphToView();
  });

  // Mouse wheel zoom
  svgWrapper.addEventListener('wheel', (e) => {
    e.preventDefault();
    const rect = svgWrapper.getBoundingClientRect();
    const mouseX = e.clientX - rect.left;
    const mouseY = e.clientY - rect.top;
    const factor = e.deltaY < 0 ? 1.12 : 0.88;
    zoomAt(mouseX, mouseY, factor);
  }, { passive: false });

  function zoomAt(x, y, factor) {
    const newZoom = Math.max(0.2, Math.min(zoom * factor, 3.5));
    panX = x - (x - panX) * (newZoom / zoom);
    panY = y - (y - panY) * (newZoom / zoom);
    zoom = newZoom;
    updateViewportTransform();
  }

  // Pan via mouse dragging on canvas background
  svgWrapper.addEventListener('mousedown', (e) => {
    if (e.target.closest('.svg-node')) return; // handled by node click/drag
    isPanning = true;
    startMouseX = e.clientX - panX;
    startMouseY = e.clientY - panY;
    svgWrapper.style.cursor = 'grabbing';
  });

  window.addEventListener('mousemove', (e) => {
    if (isPanning) {
      panX = e.clientX - startMouseX;
      panY = e.clientY - startMouseY;
      updateViewportTransform();
    } else if (draggedNode) {
      const rect = svgWrapper.getBoundingClientRect();
      const canvasX = (e.clientX - rect.left - panX) / zoom;
      const canvasY = (e.clientY - rect.top - panY) / zoom;
      draggedNode.x = canvasX - dragOffset.x;
      draggedNode.y = canvasY - dragOffset.y;
      updateEdgesFast();
      const nodeEl = nodesLayer.querySelector(`[data-id="${escapeCssId(draggedNode.id)}"]`);
      if (nodeEl) {
        nodeEl.setAttribute('transform', `translate(${draggedNode.x}, ${draggedNode.y})`);
      }
    }
  });

  window.addEventListener('mouseup', () => {
    if (isPanning) {
      isPanning = false;
      svgWrapper.style.cursor = 'default';
    }
    if (draggedNode) {
      draggedNode = null;
    }
  });

  // Canvas click clears focus
  svg.addEventListener('click', (e) => {
    if (!e.target.closest('.svg-node') && !e.target.closest('#node-inspector')) {
      clearFocus();
    }
  });

  function updateViewportTransform() {
    viewport.setAttribute('transform', `translate(${panX}, ${panY}) scale(${zoom})`);
  }

  // --- Graph Layout Calculation ---
  function getVisibleNodes() {
    let list = allNodes;

    if (isolatedNodeId) {
      const active = nodeMap.get(isolatedNodeId);
      if (active) {
        const allowed = new Set([active.id, ...active.imports, ...active.imported_by]);
        return allNodes.filter(n => allowed.has(n.id));
      }
    }

    if (activeFilter === 'connected') {
      const connected = allNodes.filter(n => (n.imports.length > 0 || n.imported_by.length > 0));
      // Fallback if very few connected
      list = connected.length >= 3 ? connected : allNodes;
    } else if (activeFilter === 'entry') {
      const entryIds = new Set();
      allNodes.filter(n => n.is_entry_point).forEach(n => {
        entryIds.add(n.id);
        n.imports.forEach(i => entryIds.add(i));
      });
      list = allNodes.filter(n => entryIds.has(n.id) || n.is_entry_point);
      if (list.length === 0) list = allNodes;
    } else if (activeFilter === 'components') {
      list = allNodes.filter(n => 
        n.layer === 'application_layer' || 
        /\.(jsx|tsx|vue|svelte)$/i.test(n.name) || 
        /component/i.test(n.path)
      );
      if (list.length === 0) list = allNodes;
    }

    return list;
  }

  function updateLayoutAndRender() {
    const visibleNodes = getVisibleNodes();
    const visibleIds = new Set(visibleNodes.map(n => n.id));
    const visibleEdges = allEdges.filter(e => visibleIds.has(e.source) && visibleIds.has(e.target));

    // Update stats badge
    const statsBadge = container.querySelector('#arch-stats-badge');
    if (statsBadge) {
      statsBadge.textContent = `${visibleEdges.length} connections · ${visibleNodes.length} modules`;
    }

    // Topological Tier Assignment
    const tiers = {
      0: [], // Entry Points
      1: [], // Pages / Routers / High-Level
      2: [], // Core Components & Context
      3: [], // Services, Logic & Hooks
      4: []  // Utilities, Primitives, Leaf files
    };

    visibleNodes.forEach(node => {
      if (node.is_entry_point || (node.imported_by.length === 0 && node.imports.length > 0)) {
        tiers[0].push(node);
      } else if (node.layer === 'services_logic' || node.layer === 'data_models') {
        tiers[3].push(node);
      } else if (node.imports.length === 0 && node.imported_by.length > 0) {
        tiers[4].push(node);
      } else if (node.imported_by.some(parent => tiers[0].some(t => t.id === parent))) {
        tiers[1].push(node);
      } else {
        tiers[2].push(node);
      }
    });

    // Compute layout positions
    nodePositions = {};
    const nodeWidth = 145;
    const nodeHeight = 36;
    const verticalGap = 85;
    const horizontalGap = 24;

    let currentY = 50;

    Object.keys(tiers).forEach(tKey => {
      const tierNodes = tiers[tKey];
      if (tierNodes.length === 0) return;

      // Barycentric horizontal ordering (cluster related nodes)
      tierNodes.sort((a, b) => {
        const aScore = a.imported_by.length - a.imports.length;
        const bScore = b.imported_by.length - b.imports.length;
        return bScore - aScore;
      });

      // Wrap into max 4 columns per tier
      const maxCols = Math.min(4, Math.max(1, Math.ceil(Math.sqrt(tierNodes.length * 2))));
      const rowCount = Math.ceil(tierNodes.length / maxCols);

      for (let r = 0; r < rowCount; r++) {
        const rowNodes = tierNodes.slice(r * maxCols, (r + 1) * maxCols);
        const totalRowWidth = rowNodes.length * (nodeWidth + horizontalGap) - horizontalGap;
        const startX = Math.max(40, 240 - totalRowWidth / 2);

        rowNodes.forEach((node, colIdx) => {
          nodePositions[node.id] = {
            id: node.id,
            x: startX + colIdx * (nodeWidth + horizontalGap),
            y: currentY,
            width: nodeWidth,
            height: nodeHeight,
            node: node
          };
        });
        currentY += verticalGap;
      }
    });

    renderSvgGraphElements(visibleNodes, visibleEdges);
    updateHighlightState();
    fitGraphToView();
  }

  function renderSvgGraphElements(nodes, edges) {
    // 1. Render Edges with curved Bezier paths
    let edgesHtml = '';
    edges.forEach(edge => {
      const src = nodePositions[edge.source];
      const tgt = nodePositions[edge.target];
      if (!src || !tgt) return;

      const pathD = computeEdgePath(src, tgt);
      edgesHtml += `
        <path class="svg-edge" 
              data-source="${escapeAttr(edge.source)}" 
              data-target="${escapeAttr(edge.target)}" 
              d="${pathD}" 
              stroke="#94a3b8" 
              stroke-width="1.5" 
              fill="none" 
              marker-end="url(#arrow-default)" 
              opacity="0.45" />
      `;
    });
    edgesLayer.innerHTML = edgesHtml;

    // 2. Render Nodes
    let nodesHtml = '';
    nodes.forEach(node => {
      const pos = nodePositions[node.id];
      if (!pos) return;

      const isEntry = node.is_entry_point;
      const isTest = node.is_test_file;
      const icon = getFileIcon(node.name);

      let strokeColor = isEntry ? '#f59e0b' : isTest ? '#a855f7' : '#cbd5e1';
      let bgColor = isEntry ? '#fffbeb' : '#ffffff';
      let badgeLabel = `↓${node.imported_by_count} ↑${node.imports_count}`;

      // Smart label display without ugly 12-char cutoff
      const displayName = node.name.length > 18 ? node.name.slice(0, 16) + '…' : node.name;

      nodesHtml += `
        <g class="svg-node" data-id="${escapeAttr(node.id)}" transform="translate(${pos.x}, ${pos.y})" style="cursor: pointer;">
          <rect class="node-box" 
                width="${pos.width}" 
                height="${pos.height}" 
                rx="7" 
                fill="${bgColor}" 
                stroke="${strokeColor}" 
                stroke-width="1.5" 
                filter="url(#node-shadow)" />
          <!-- Icon -->
          <text x="9" y="23" font-size="13">${icon}</text>
          <!-- Filename -->
          <text class="node-label" x="28" y="22" font-family="-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif" font-size="11" font-weight="600" fill="#1e293b">
            ${escapeHtml(displayName)}
          </text>
          <!-- In/Out count badge pill -->
          <g transform="translate(${pos.width - 34}, 9)">
            <rect width="28" height="18" rx="4" fill="#f1f5f9" />
            <text x="14" y="13" font-family="ui-monospace, monospace" font-size="9" font-weight="700" fill="#64748b" text-anchor="middle">
              ${node.imported_by_count}
            </text>
          </g>
        </g>
      `;
    });
    nodesLayer.innerHTML = nodesHtml;

    // Bind Node Event Listeners
    nodesLayer.querySelectorAll('.svg-node').forEach(g => {
      const id = g.getAttribute('data-id');

      // Click
      g.addEventListener('click', (e) => {
        e.stopPropagation();
        focusNode(id);
      });

      // Hover
      g.addEventListener('mouseenter', () => {
        if (!focusedNodeId) {
          highlightConnections(id);
        }
      });
      g.addEventListener('mouseleave', () => {
        if (!focusedNodeId) {
          clearHighlight();
        }
      });

      // Drag node
      g.addEventListener('mousedown', (e) => {
        e.stopPropagation();
        const pos = nodePositions[id];
        if (pos) {
          draggedNode = pos;
          const rect = svgWrapper.getBoundingClientRect();
          const canvasX = (e.clientX - rect.left - panX) / zoom;
          const canvasY = (e.clientY - rect.top - panY) / zoom;
          dragOffset.x = canvasX - pos.x;
          dragOffset.y = canvasY - pos.y;
        }
      });
    });
  }

  function computeEdgePath(src, tgt) {
    // If target is below source
    if (tgt.y > src.y + 15) {
      const x1 = src.x + src.width / 2;
      const y1 = src.y + src.height;
      const x2 = tgt.x + tgt.width / 2;
      const y2 = tgt.y;
      const dy = Math.max(25, (y2 - y1) * 0.45);
      return `M ${x1} ${y1} C ${x1} ${y1 + dy}, ${x2} ${y2 - dy}, ${x2} ${y2}`;
    }
    // If target is above or on same level (lateral curve)
    const isTargetRight = tgt.x > src.x;
    const x1 = isTargetRight ? src.x + src.width : src.x;
    const y1 = src.y + src.height / 2;
    const x2 = isTargetRight ? tgt.x : tgt.x + tgt.width;
    const y2 = tgt.y + tgt.height / 2;
    const dx = Math.max(30, Math.abs(x2 - x1) * 0.5);
    return `M ${x1} ${y1} C ${isTargetRight ? x1 + dx : x1 - dx} ${y1}, ${isTargetRight ? x2 - dx : x2 + dx} ${y2}, ${x2} ${y2}`;
  }

  function updateEdgesFast() {
    edgesLayer.querySelectorAll('.svg-edge').forEach(edgeEl => {
      const srcId = edgeEl.getAttribute('data-source');
      const tgtId = edgeEl.getAttribute('data-target');
      const src = nodePositions[srcId];
      const tgt = nodePositions[tgtId];
      if (src && tgt) {
        edgeEl.setAttribute('d', computeEdgePath(src, tgt));
      }
    });
  }

  // --- Interactive Highlight / Trace Mode ---
  function highlightConnections(nodeId) {
    const node = nodeMap.get(nodeId);
    if (!node) return;

    const outTargets = new Set(node.imports);
    const inSources = new Set(node.imported_by);

    // Dim unrelated nodes
    nodesLayer.querySelectorAll('.svg-node').forEach(g => {
      const id = g.getAttribute('data-id');
      const box = g.querySelector('.node-box');

      if (id === nodeId) {
        g.style.opacity = '1';
        box.setAttribute('stroke', '#2563eb');
        box.setAttribute('stroke-width', '2.5');
        box.setAttribute('filter', 'url(#node-active-glow)');
      } else if (outTargets.has(id)) {
        // Direct dependency (imports) -> Blue
        g.style.opacity = '1';
        box.setAttribute('stroke', '#3b82f6');
        box.setAttribute('stroke-width', '2');
        box.setAttribute('fill', '#eff6ff');
      } else if (inSources.has(id)) {
        // Dependent (imported by / blast radius) -> Orange
        g.style.opacity = '1';
        box.setAttribute('stroke', '#ea580c');
        box.setAttribute('stroke-width', '2');
        box.setAttribute('fill', '#fff7ed');
      } else {
        g.style.opacity = '0.15';
        box.setAttribute('filter', 'url(#node-shadow)');
      }
    });

    // Highlight edges
    edgesLayer.querySelectorAll('.svg-edge').forEach(edgeEl => {
      const src = edgeEl.getAttribute('data-source');
      const tgt = edgeEl.getAttribute('data-target');

      if (src === nodeId) {
        // Outgoing dependency
        edgeEl.setAttribute('stroke', '#2563eb');
        edgeEl.setAttribute('stroke-width', '2.5');
        edgeEl.setAttribute('stroke-dasharray', '4 2');
        edgeEl.setAttribute('opacity', '1');
        edgeEl.setAttribute('marker-end', 'url(#arrow-outgoing)');
      } else if (tgt === nodeId) {
        // Incoming dependent
        edgeEl.setAttribute('stroke', '#ea580c');
        edgeEl.setAttribute('stroke-width', '2.5');
        edgeEl.setAttribute('stroke-dasharray', '4 2');
        edgeEl.setAttribute('opacity', '1');
        edgeEl.setAttribute('marker-end', 'url(#arrow-incoming)');
      } else {
        edgeEl.setAttribute('opacity', '0.05');
      }
    });
  }

  function clearHighlight() {
    nodesLayer.querySelectorAll('.svg-node').forEach(g => {
      const id = g.getAttribute('data-id');
      const node = nodeMap.get(id);
      const isEntry = node?.is_entry_point;
      const isTest = node?.is_test_file;
      const box = g.querySelector('.node-box');

      g.style.opacity = '1';
      box.setAttribute('stroke', isEntry ? '#f59e0b' : isTest ? '#a855f7' : '#cbd5e1');
      box.setAttribute('stroke-width', '1.5');
      box.setAttribute('fill', isEntry ? '#fffbeb' : '#ffffff');
      box.setAttribute('filter', 'url(#node-shadow)');
    });

    edgesLayer.querySelectorAll('.svg-edge').forEach(edgeEl => {
      edgeEl.setAttribute('stroke', '#94a3b8');
      edgeEl.setAttribute('stroke-width', '1.5');
      edgeEl.removeAttribute('stroke-dasharray');
      edgeEl.setAttribute('opacity', '0.45');
      edgeEl.setAttribute('marker-end', 'url(#arrow-default)');
    });
  }

  function focusNode(nodeId) {
    focusedNodeId = nodeId;
    const node = nodeMap.get(nodeId);
    if (node) {
      highlightConnections(nodeId);
      showInspector(node);

      // Smooth pan to center this node
      const pos = nodePositions[nodeId];
      if (pos) {
        panX = (svgWrapper.clientWidth / 2) - (pos.x + pos.width / 2) * zoom;
        panY = (svgWrapper.clientHeight / 2) - (pos.y + pos.height / 2) * zoom;
        updateViewportTransform();
      }
    }
  }

  function clearFocus() {
    focusedNodeId = null;
    clearHighlight();
    inspector.style.display = 'none';
  }

  function updateHighlightState() {
    if (searchQuery) {
      nodesLayer.querySelectorAll('.svg-node').forEach(g => {
        const id = g.getAttribute('data-id');
        const node = nodeMap.get(id);
        const matches = node && (node.name.toLowerCase().includes(searchQuery) || node.path.toLowerCase().includes(searchQuery));
        g.style.opacity = matches ? '1' : '0.15';
        const box = g.querySelector('.node-box');
        if (matches) {
          box.setAttribute('stroke', '#2563eb');
          box.setAttribute('stroke-width', '2');
        }
      });
      edgesLayer.querySelectorAll('.svg-edge').forEach(e => e.setAttribute('opacity', '0.08'));
    } else if (focusedNodeId) {
      highlightConnections(focusedNodeId);
    } else {
      clearHighlight();
    }
  }

  function fitGraphToView() {
    const keys = Object.keys(nodePositions);
    if (keys.length === 0) return;

    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    keys.forEach(k => {
      const p = nodePositions[k];
      if (p.x < minX) minX = p.x;
      if (p.x + p.width > maxX) maxX = p.x + p.width;
      if (p.y < minY) minY = p.y;
      if (p.y + p.height > maxY) maxY = p.y + p.height;
    });

    const graphW = maxX - minX + 80;
    const graphH = maxY - minY + 80;
    const viewW = svgWrapper.clientWidth || 340;
    const viewH = svgWrapper.clientHeight || 440;

    const scaleX = viewW / graphW;
    const scaleY = viewH / graphH;
    zoom = Math.min(1.2, Math.max(0.35, Math.min(scaleX, scaleY)));

    panX = (viewW - (maxX + minX) * zoom) / 2;
    panY = Math.max(20, (viewH - (maxY + minY) * zoom) / 2);

    updateViewportTransform();
  }

  function showInspector(node) {
    inspector.style.display = 'block';
    container.querySelector('#inspect-file-icon').textContent = getFileIcon(node.name);
    container.querySelector('#inspect-file-name').textContent = node.name;
    container.querySelector('#inspect-file-path').textContent = node.path;
    container.querySelector('#inspect-symbols-count').textContent = `${node.symbols_count || 0} symbols`;
    container.querySelector('#inspect-imports-count').textContent = `Imports ${node.imports.length} files`;
    container.querySelector('#inspect-dependents-count').textContent = `Used by ${node.imported_by.length} files`;
    container.querySelector('#btn-inspect-gh').href = node.github_url;

    const depsSection = container.querySelector('#inspect-deps-section');
    depsSection.innerHTML = '';

    // Imports list (callees)
    if (node.imports.length > 0) {
      const outBlock = document.createElement('div');
      outBlock.innerHTML = `
        <div style="font-size: 10px; font-weight: 700; color: #2563eb; text-transform: uppercase; margin-bottom: 3px;">
          Imports (${node.imports.length}):
        </div>
        <div style="display: flex; flex-wrap: wrap; gap: 4px;">
          ${node.imports.map(tgtId => {
            const tgtNode = nodeMap.get(tgtId);
            const label = tgtNode ? tgtNode.name : tgtId.split('/').pop();
            return `<button class="chip jump-node-btn" data-id="${escapeAttr(tgtId)}" style="font-size: 10px; padding: 1px 6px; background: #eff6ff; border-color: #bfdbfe; color: #1d4ed8;">${escapeHtml(label)}</button>`;
          }).join('')}
        </div>
      `;
      depsSection.appendChild(outBlock);
    }

    // Dependents list (callers - blast radius)
    if (node.imported_by.length > 0) {
      const inBlock = document.createElement('div');
      inBlock.style.marginTop = '4px';
      inBlock.innerHTML = `
        <div style="font-size: 10px; font-weight: 700; color: #ea580c; text-transform: uppercase; margin-bottom: 3px;">
          Downstream Dependents (${node.imported_by.length}):
        </div>
        <div style="display: flex; flex-wrap: wrap; gap: 4px;">
          ${node.imported_by.map(srcId => {
            const srcNode = nodeMap.get(srcId);
            const label = srcNode ? srcNode.name : srcId.split('/').pop();
            return `<button class="chip jump-node-btn" data-id="${escapeAttr(srcId)}" style="font-size: 10px; padding: 1px 6px; background: #fff7ed; border-color: #fed7aa; color: #c2410c;">${escapeHtml(label)}</button>`;
          }).join('')}
        </div>
      `;
      depsSection.appendChild(inBlock);
    }

    if (node.imports.length === 0 && node.imported_by.length === 0) {
      depsSection.innerHTML = `<span style="color: var(--text-muted); font-size: 11px;">Standalone file with no internal dependencies mapped.</span>`;
    }

    // Click jump to connected node
    depsSection.querySelectorAll('.jump-node-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const id = btn.getAttribute('data-id');
        focusNode(id);
      });
    });

    // Isolate module button
    const isolateBtn = container.querySelector('#btn-isolate-module');
    isolateBtn.textContent = isolatedNodeId === node.id ? '✕ Exit Focus' : '🔍 Focus Subgraph';
    isolateBtn.onclick = () => {
      if (isolatedNodeId === node.id) {
        isolatedNodeId = null;
      } else {
        isolatedNodeId = node.id;
      }
      updateLayoutAndRender();
      focusNode(node.id);
    };

    // Ask AI
    const askBtn = container.querySelector('#btn-inspect-ask');
    askBtn.onclick = () => onInspectFile(node.path);
  }

  // Initial layout render on next frame
  requestAnimationFrame(() => {
    updateLayoutAndRender();
  });
}

/**
 * Normalizes graph data so edges accurately map to existing nodes
 * with bidirectional lookup arrays.
 */
function normalizeGraphData(rawNodes, rawEdges) {
  const nodeMap = new Map();
  const nodes = [];

  rawNodes.forEach(rn => {
    const nodeObj = {
      ...rn,
      id: rn.path,
      imports: Array.isArray(rn.imports) ? [...rn.imports] : [],
      imported_by: Array.isArray(rn.imported_by) ? [...rn.imported_by] : [],
      imports_count: rn.imports_count || 0,
      imported_by_count: rn.imported_by_count || 0
    };
    nodeMap.set(rn.path, nodeObj);
    nodes.push(nodeObj);
  });

  const edges = [];
  const edgeSet = new Set();

  rawEdges.forEach(re => {
    const src = re.source;
    const tgt = re.target;

    if (nodeMap.has(src) && nodeMap.has(tgt) && src !== tgt) {
      const key = `${src}->${tgt}`;
      if (!edgeSet.has(key)) {
        edgeSet.add(key);
        edges.push({ ...re, source: src, target: tgt, type: re.type || 'imports' });

        // Ensure bidirectional arrays are in sync
        const srcNode = nodeMap.get(src);
        const tgtNode = nodeMap.get(tgt);
        if (srcNode && !srcNode.imports.includes(tgt)) {
          srcNode.imports.push(tgt);
          srcNode.imports_count = srcNode.imports.length;
        }
        if (tgtNode && !tgtNode.imported_by.includes(src)) {
          tgtNode.imported_by.push(src);
          tgtNode.imported_by_count = tgtNode.imported_by.length;
        }
      }
    }
  });

  return { nodes, edges, nodeMap };
}

function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

function escapeAttr(str) {
  return escapeHtml(str);
}

function escapeCssId(str) {
  return String(str).replace(/[^a-zA-Z0-9_-]/g, '\\$&');
}
