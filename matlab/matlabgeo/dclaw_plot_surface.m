% dclaw_plot_surface.m  (SCRIPT)
%
% Plot the flow surface (eta2) colored by eta2color using PlotType=15 config.
% NO ALPHA SUPPORT for PlotType=15 (truecolor surfaces + alpha cause errors).
% Dry/covered masking is handled by NaN masking only.

% ----------------------------------------------------------------------
% Pull plotcfg / fieldmeta robustly
% ----------------------------------------------------------------------
if ~exist('plotcfg','var') || ~isstruct(plotcfg) || ~isfield(plotcfg,'field')
    global DCLAW_PLOT
    if isstruct(DCLAW_PLOT) && isfield(DCLAW_PLOT,'plotcfg')
        plotcfg = DCLAW_PLOT.plotcfg;
    end
end

if ~exist('plotcfg','var') || ~isstruct(plotcfg) || ~isfield(plotcfg,'field')
    try
        plotcfg = evalin('base','plotcfg');
    catch
        plotcfg = struct();
    end
end

if ~exist('fieldmeta','var') || ~isstruct(fieldmeta)
    try
        fieldmeta = evalin('base','fieldmeta');
    catch
        fieldmeta = struct();
    end
end

if ~isstruct(plotcfg) || ~isfield(plotcfg,'field')
    error('dclaw_plot_surface: plotcfg missing/invalid. Expected plotcfg.field.* for PlotType=15.');
end

% ----------------------------------------------------------------------
% Resolve colormap table
% ----------------------------------------------------------------------
[C, is_discrete, cmmeta] = dclaw_resolve_colormap(plotcfg, fieldmeta);
if isempty(C)
    error('dclaw_plot_surface: no colormap resolved (check plotcfg.field.presets.<active>.colormap).');
end

% Ensure Nx4 for mapzcolors
if size(C,2) == 3
    zvals = eta2color(~isnan(eta2color));
    if isempty(zvals)
        zmin = 0; zmax = 1;
    else
        zmin = min(zvals(:)); zmax = max(zvals(:));
        if zmin == zmax
            zmin = zmin - 0.5;
            zmax = zmax + 0.5;
        end
    end
    C = [linspace(zmin, zmax, size(C,1)).', C];
elseif size(C,2) ~= 4
    error('dclaw_plot_surface: resolved colormap must be Nx3 or Nx4; got %dx%d.', size(C,1), size(C,2));
end

% Map scalar -> RGB truecolor
% Map scalar -> RGB truecolor
if is_discrete
    breaks = cmmeta.breaks(:);
    bin_rgb = C(:,2:4);  % C is bin-colored (nbins x4)
    eta2colors = mapzcolors_discrete_bins(eta2color, breaks, bin_rgb, 'Closed','right');
else
    eta2colors = mapzcolors(eta2color, C, 0);
end

% ----------------------------------------------------------------------
% Lock colormap + CLim for colorbar consistency (discrete mode)
% NOTE: surface is truecolor, so CLim doesn't affect the surface colors,
% but it DOES control the colorbar scale/ticks. We force it here so the
% colorbar stays consistent across frames regardless of data range.
% ----------------------------------------------------------------------
if is_discrete
    ax = gca;

    breaks = cmmeta.breaks(:);
    if ~isempty(breaks)
        bin_rgb = C(:,2:4);  % nbins-by-3

        % Use the same colors for the colorbar
        colormap(ax, bin_rgb);

        lo = breaks(1);
        hi = breaks(end);

        % tiny pad helps avoid edge/roundoff weirdness at the top bin
        pad = max(eps(max(1,abs(hi))), 1e-12*(hi-lo+1));
        set(ax, 'CLimMode','manual', 'CLim',[lo, hi + pad]);
    end
end

% ----------------------------------------------------------------------
% Masking (AMR covered + dry) -- NO ALPHA
% ----------------------------------------------------------------------
if ~exist('covered_ind','var')
    set_covered_ind
end

% Use dry_ind only (no alpha_ind)
[dry_ind, ~] = dclaw_set_dry_ind(h2, dry_cutoff, alpha_cutoff);

mask = covered_ind .* dry_ind;  % NaNs propagate

Zplot = eta2 .* mask;

bad = isnan(mask);   % mask is NaN on dry/covered
if any(bad(:))
    eta2colors(repmat(bad,[1 1 3])) = NaN;
end


% ----------------------------------------------------------------------
% Plot (explicitly force opaque surface)
% ----------------------------------------------------------------------
hsurf = surf(X, Y, Zplot, eta2colors);

% Ensure NO alpha properties are set (avoid MATLAB warnings)
try
    set(hsurf, 'FaceAlpha', 1.0);
catch
end
try
    set(hsurf, 'AlphaData', []);
catch
end
try
    set(hsurf, 'AlphaDataMapping', 'none');
catch
end
try
    set(hsurf, 'EdgeAlpha', 0.0);
catch
end

% Optional grid edges
if exist('PlotGridEdges','var') && numel(PlotGridEdges) >= level && PlotGridEdges(level) == 1
    line(xedge, 0*xedge + yedge(1),   eta2(:,1)   + 1000, 'Color','k','LineWidth',1);
    line(xedge, 0*xedge + yedge(end), eta2(:,end) + 1000, 'Color','k','LineWidth',1);
    line(0*yedge + xedge(1),   yedge, eta2(1,:)   + 1000, 'Color','k','LineWidth',1);
    line(0*yedge + xedge(end), yedge, eta2(end,:) + 1000, 'Color','k','LineWidth',1);
end

% expose handle for afterframe colorbar parent
try, assignin('base','hsurf',hsurf); catch, end


