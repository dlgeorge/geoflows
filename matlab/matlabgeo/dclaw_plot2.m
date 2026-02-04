% dclaw_plot2.m  (SCRIPT, drop-in style)
%
% PlotType==15: JSON-controlled D-Claw surface plot.
%
% Expects (from plotframe2):
%   data, mx, my, xedge, yedge, mq, level, PlotTopo, PlotFlow, etc.
%
% Expects (from setprob.m):
%   plotcfg, plotcache (recommended). If missing, will attempt base fallback.

% ---------------- defaults ----------------
if ~exist('PlotTopo','var') || isempty(PlotTopo), PlotTopo = 1; end
if ~exist('PlotFlow','var') || isempty(PlotFlow), PlotFlow = 1; end

% ---------------- obtain plotcfg / plotcache without clobber ----------------
if ~exist('plotcfg','var') || ~isstruct(plotcfg) || ~isfield(plotcfg,'field')
    try
        plotcfg = evalin('base','plotcfg');
    catch
        plotcfg = struct();
    end
end

if ~exist('plotcache','var') || ~isstruct(plotcache)
    try
        plotcache = evalin('base','plotcache');
    catch
        plotcache = struct();
    end
end

% Fail early with a helpful message
if ~isstruct(plotcfg) || ~isfield(plotcfg,'field')
    error(['dclaw_plot2: plotcfg missing/invalid. ' ...
           'For PlotType==15 setprob.m must create plotcfg.field (JSON config).']);
end

% ---------------- normalize data orientation ----------------
% In plotframe2, data = amrdata(ng).data; then data = data';  (often meqn x mx*my)
% Here we want (mx*my x meqn).
if size(data,1) ~= mx*my && size(data,2) == mx*my
    data = data.';  % now (mx*my x meqn)
end

meqn = size(data,2);
neta = meqn;  % last component assumed to be eta

% ---------------- compute cell-centered arrays ----------------
h   = reshape(data(:,1),mx,my);

hu = zeros(mx,my); hv = zeros(mx,my); hm = zeros(mx,my); p = zeros(mx,my);
if meqn >= 2, hu = reshape(data(:,2),mx,my); end
if meqn >= 3, hv = reshape(data(:,3),mx,my); end
if meqn >= 4, hm = reshape(data(:,4),mx,my); end
if meqn >= 5, p  = reshape(data(:,5),mx,my); end

eta  = reshape(data(:,neta),mx,my);
topo = reshape(data(:,neta) - data(:,1),mx,my);   % B = eta - h

[X,Y] = ndgrid(xedge,yedge); %#ok<NASGU>

% augment to edges (repeat last row/col)
h2    = aug_edges(h);   %#ok<NASGU>
hu2   = aug_edges(hu);  %#ok<NASGU>
hv2   = aug_edges(hv);  %#ok<NASGU>
hm2   = aug_edges(hm);  %#ok<NASGU>
p2    = aug_edges(p);   %#ok<NASGU>
eta2  = aug_edges(eta); %#ok<NASGU>
topo2 = aug_edges(topo);%#ok<NASGU>

% ---------------- compute scalar field for coloring ----------------
F = dclaw_compute_field(data, mx, my, xedge, yedge, mq, plotcfg, plotcache);
if ~isstruct(F) || ~isfield(F,'Z') || isempty(F.Z)
    error('dclaw_plot2: dclaw_compute_field returned no field (missing F.Z).');
end

eta2color = F.Z; %#ok<NASGU>

% Make metadata visible to functions/scripts that look in base
fieldmeta = F; %#ok<NASGU>
try
    assignin('base','plotcfg',   plotcfg);
    assignin('base','plotcache', plotcache);
    assignin('base','fieldmeta', fieldmeta);
catch
end

% ---------------- plot topo + flow ----------------
if PlotTopo
    dclaw_plot_topo
end

if PlotFlow
    dclaw_plot_surface
end

view(2)
axis tight

% Expose surface handle for afterframe (optional)
try
    assignin('base','hsurf',hsurf);
catch
end

% ======================================================================
% local helper
% ======================================================================
function A2 = aug_edges(A)
[mx_,my_] = size(A);
A2 = zeros(mx_+1,my_+1);
A2(1:mx_,1:my_) = A;
A2(:,my_+1) = A2(:,my_);
A2(mx_+1,:) = A2(mx_,:);
end
