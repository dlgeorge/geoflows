function hcbar = apply_colorbar(cfg, hsurf)
%APPLY_COLORBAR Create/format colorbar using cfg.colorbar.
% Returns handle (or [] if none).
%
% Adds discrete bins controlled by cfg.colorbar.breaks with compact labels.
%
% Key fields:
%   cfg.colorbar.show (bool)
%   cfg.colorbar.parent: 'hsurf_parent' (default) | 'gca'
%   cfg.colorbar.location (string)
%   cfg.colorbar.font_size (number)
%   cfg.colorbar.label (string)
%
% Discrete:
%   cfg.colorbar.discrete (bool)
%   cfg.colorbar.breaks   (numeric vector) -> bin edges (N edges => N+1 bins)
%   cfg.colorbar.cmap_mode: 'var' (default) | 'name'
%   cfg.colorbar.cmap_var  (string) -> base-workspace variable name (Nx4 or Nx3)
%   cfg.colorbar.cmap_name (string) -> e.g. 'turbo','parula','jet'
%
% Tick label formatting:
%   cfg.colorbar.tick_label_style : 'compact' (default) | 'range'
%   cfg.colorbar.tick_label_fmt   : '%.2g' (default), '%.3f', '%.1e', etc.
%   cfg.colorbar.tick_label_leq   : '≤' (default) or '<='
%   cfg.colorbar.tick_label_geq   : '≥' (default) or '>='

hcbar = [];

% ---- guard ----
if ~isstruct(cfg) || ~isfield(cfg,'colorbar') || ~isstruct(cfg.colorbar)
    return
end
cb = cfg.colorbar;

if ~isfield(cb,'show') || ~logical(cb.show)
    return
end

% ---- choose parent axes ----
parent_mode = local_getstr(cb,'parent','hsurf_parent');
switch lower(parent_mode)
    case 'gca'
        ax = gca;
    otherwise
        try
            ax = hsurf.Parent;
        catch
            ax = gca;
        end
end

% ---- discrete? ----
is_discrete = local_getbool(cb,'discrete',false);

% ---- breaks ----
breaks = local_getvec(cb,'breaks',[]);
have_breaks = ~isempty(breaks);

% ---- create colorbar ----
try
    if is_discrete && have_breaks
        breaks = breaks(:)';               % row
        breaks = breaks(isfinite(breaks)); % sanitize
        breaks = unique(breaks,'stable');
        if numel(breaks) < 1
            have_breaks = false;
        else
            nbins = numel(breaks) + 1;

            % --- build colormap RGB for nbins ---
            cmap_mode = lower(local_getstr(cb,'cmap_mode','var'));

            if strcmp(cmap_mode,'name')
                cname = local_getstr(cb,'cmap_name','parula');
                rgb = local_sample_colormap_by_name(cname, nbins);
            else
                % 'var' (default)
                vname = local_getstr(cb,'cmap_var','');
                rgb = [];
                if ~isempty(vname)
                    try
                        v = evalin('base', vname);
                    catch
                        v = [];
                    end
                    if isnumeric(v) && size(v,2) == 4
                        rgb = v(:,2:4);
                    elseif isnumeric(v) && size(v,2) == 3
                        rgb = v;
                    end
                end
                if isempty(rgb)
                    rgb = colormap(ax);
                end
                rgb = local_resample_rgb(rgb, nbins);
            end

            colormap(ax, rgb);

            % Place ticks in bin centers on [0,1]
            try, caxis(ax, [0 1]); catch, end

            ticks  = linspace(0,1,nbins+1);
            dt     = ticks(2) - ticks(1);
            cticks = ticks(1:end-1) + 0.5*dt;

            % ---- labels from breaks ----
            style = lower(local_getstr(cb,'tick_label_style','compact'));
            fmt   = local_getstr(cb,'tick_label_fmt','%.2g');
            leq   = local_getstr(cb,'tick_label_leq','≤');
            geq   = local_getstr(cb,'tick_label_geq','≥');

            labels = local_make_break_labels(breaks, style, fmt, leq, geq);

            hcbar = colorbar('peer', ax, 'Ticks', cticks, 'TickLabels', labels);
        end
    end

    if isempty(hcbar)
        % Legacy behavior:
        % - discrete without breaks -> use colorbar_discrete if available
        % - otherwise -> normal colorbar
        if is_discrete && exist('colorbar_discrete','file') == 2
            cmap = [];
            vname = local_getstr(cb,'cmap_var','');
            if ~isempty(vname)
                try
                    cmap = evalin('base', vname);
                catch
                    cmap = colormap(ax);
                end
            else
                cmap = colormap(ax);
            end
            hcbar = colorbar_discrete(cmap, ax);
        else
            hcbar = colorbar(ax);
        end
    end

catch ME
    warning('apply_colorbar: failed to create colorbar: %s', ME.message);
    hcbar = [];
    return
end

% ---- format (common) ----
if isempty(hcbar), return; end

loc = local_getstr(cb,'location','');
if ~isempty(loc)
    try, set(hcbar,'Location',loc); catch, end
end

fs = local_getnum(cb,'font_size',[]);
if ~isempty(fs)
    try, set(hcbar,'FontSize',fs); catch, end
end

lab = local_getstr(cb,'label','');
if ~isempty(lab)
    try, ylabel(hcbar, lab); catch, end
end

end

% =========================================================================
% local helpers
% =========================================================================

function s = local_getstr(st, field, dflt)
s = dflt;
if isstruct(st) && isfield(st,field) && ~isempty(st.(field))
    try
        s = char(string(st.(field)));
    catch
        s = dflt;
    end
end
end

function tf = local_getbool(st, field, dflt)
tf = dflt;
if isstruct(st) && isfield(st,field) && ~isempty(st.(field))
    try
        tf = logical(st.(field));
    catch
        tf = dflt;
    end
end
end

function v = local_getnum(st, field, dflt)
v = dflt;
if isstruct(st) && isfield(st,field) && ~isempty(st.(field))
    x = st.(field);
    if isnumeric(x) && isscalar(x) && isfinite(x)
        v = x;
    end
end
end

function a = local_getvec(st, field, dflt)
a = dflt;
if isstruct(st) && isfield(st,field) && ~isempty(st.(field))
    x = st.(field);
    if isnumeric(x)
        a = x;
    end
end
end

function labels = local_make_break_labels(breaks, style, fmt, leq, geq)
% breaks: [b1 b2 ... bN]
nbins = numel(breaks) + 1;
labels = cell(nbins,1);

bstr = @(x) sprintf(fmt, x);

switch style
    case 'range'
        labels{1} = ['< ' bstr(breaks(1))];
        for k = 2:nbins-1
            labels{k} = [bstr(breaks(k-1)) ' to ' bstr(breaks(k))];
        end
        labels{nbins} = ['> ' bstr(breaks(end))];

    otherwise % 'compact' default
        % ≤ b1, b1–b2, ..., ≥ bN
        labels{1} = [leq ' ' bstr(breaks(1))];
        for k = 2:nbins-1
            labels{k} = [bstr(breaks(k-1)) '–' bstr(breaks(k))];
        end
        labels{nbins} = [geq ' ' bstr(breaks(end))];
end
end

function rgb = local_sample_colormap_by_name(name, n)
rgb = [];
try
    f = str2func(name);
    rgb = f(n);
catch
    try
        rgb = parula(n);
    catch
        rgb = jet(n);
    end
end
if ~isnumeric(rgb) || size(rgb,2) ~= 3
    rgb = jet(n);
end
end

function rgb2 = local_resample_rgb(rgb, n)
if ~isnumeric(rgb) || size(rgb,2) ~= 3
    rgb2 = jet(n);
    return
end
m = size(rgb,1);
if m == n
    rgb2 = rgb;
    return
end
x  = linspace(0,1,m);
xi = linspace(0,1,n);
rgb2 = zeros(n,3);
for c = 1:3
    rgb2(:,c) = interp1(x, rgb(:,c), xi, 'linear');
end
rgb2 = max(0, min(1, rgb2));
end
