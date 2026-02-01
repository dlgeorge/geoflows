% dclaw_plot2.m  (SCRIPT, drop-in style)
%
% Clean PlotType==13 style plot using dclaw_compute_field for coloring.
% IMPORTANT: This is a SCRIPT on purpose so it can see plotframe2 variables:
%   data, mx, my, xedge, yedge, mq, level, PlotTopo, PlotFlow, etc.
%
% mq is treated literally as the q-column index (h,hu,hv,hm,p,...).
% No remapping of mq->derived quantity happens here; derived fields belong in
% dclaw_compute_field (selected by config / name).

% ---------------- defaults ----------------
if ~exist('PlotTopo','var')
    PlotTopo = 1;
    disp('*** setting PlotTopo = 1. Set to 0 to suppress topography');
end
if ~exist('PlotFlow','var')
    PlotFlow = 1;
    disp('*** setting PlotFlow = 1. Set to 0 to suppress plotting flow');
end

% ---------------- basic q arrays ----------------
meqn  = size(data,2);
neta  = meqn;

h   = reshape(data(:,1),mx,my);
hu  = reshape(data(:,2),mx,my);
hv  = reshape(data(:,3),mx,my);
hm  = reshape(data(:,4),mx,my);
p   = reshape(data(:,5),mx,my);

eta  = reshape(data(:,neta),mx,my);
topo = reshape(data(:,neta)-data(:,1),mx,my);

[X,Y] = ndgrid(xedge,yedge);     % (mx+1)x(my+1)

% augment to edges (repeat last row/col)
h2    = aug_edges(h);
hu2   = aug_edges(hu);
hv2   = aug_edges(hv);
hm2   = aug_edges(hm);
p2    = aug_edges(p);
eta2  = aug_edges(eta);
topo2 = aug_edges(topo);

% ---------------- pull plotcfg if available ----------------
plotcfg = struct();
try
    plotcfg = evalin('base','plotcfg');
    plotcache = evalin('base','plotcache');
catch
end

% ---------------- compute scalar field for coloring ----------------
F = dclaw_compute_field(data, mx, my, xedge, yedge, mq, plotcfg,plotcache);

% historical name expected by surface routine
eta2color = F.Z;

% expose metadata (optional)
try
    assignin('base','fieldmeta',F);
catch
end

% ---------------- plot topo + flow ----------------
if PlotTopo
    dclaw_plot_topo
end

if PlotFlow
    % uses eta2 and eta2color
    dclaw_plot_surface
end

view(2)
axis tight

% expose handle for afterframe (colorbar parent, etc.)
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
