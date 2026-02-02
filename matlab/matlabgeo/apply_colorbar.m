function hcbar = apply_colorbar(plotcfg, hsurf)
%APPLY_COLORBAR Draw/format a colorbar using plotcfg.field.colorbar (new schema).
%
% - Only affects the drawn colorbar.
% - Does NOT control the mapping used to color the surface (that happens in dclaw_plot_surface).
%
% Backward compatible:
%   plotcfg.colorbar

hcbar = [];

if nargin < 1 || ~isstruct(plotcfg), return; end

% ---- locate colorbar config (appearance only) ----
cbcfg = struct();
if isfield(plotcfg,'field') && isstruct(plotcfg.field) ...
        && isfield(plotcfg.field,'colorbar') && isstruct(plotcfg.field.colorbar)
    cbcfg = plotcfg.field.colorbar;
elseif isfield(plotcfg,'colorbar') && isstruct(plotcfg.colorbar)
    cbcfg = plotcfg.colorbar;  % legacy
else
    return
end

if ~logical(getfield_default(cbcfg,'show',false))
    return
end

% ---- parent axes ----
ax = [];
try
    if nargin >= 2 && ~isempty(hsurf) && isprop(hsurf,'Parent')
        ax = hsurf.Parent;
    end
catch
end
if isempty(ax)
    ax = gca;
end

% ---- create colorbar ----
try
    hcbar = colorbar(ax);
catch ME
    warning('apply_colorbar: could not create colorbar: %s', ME.message);
    hcbar = [];
    return
end

% ---- location / font / label ----
loc = getfield_default(cbcfg,'location','');
if ~isempty(loc)
    try, set(hcbar,'Location',loc); catch, end
end

fs = getfield_default(cbcfg,'font_size',[]);
if ~isempty(fs)
    try, set(hcbar,'FontSize',fs); catch, end
end

lab = getfield_default(cbcfg,'label','');
if ~isempty(lab)
    try, ylabel(hcbar, lab); catch, end
end

% ---- discrete tick labels (optional) ----
% If the mapping uses discrete breaks, format labels compactly here.
fieldmeta = struct();
try, fieldmeta = evalin('base','fieldmeta'); catch, end

try
    [C, is_discrete, meta] = dclaw_resolve_colormap(plotcfg, fieldmeta);
catch
    C = [];
    is_discrete = false;
    meta = struct('tick_label_fmt','%.3g','breaks',[]);
end

if is_discrete && ~isempty(C) && size(C,2) >= 4
    breaks = C(:,1);
    fmt = meta.tick_label_fmt;
    if isempty(fmt), fmt = '%.3g'; end

    n = numel(breaks);
    ticks = linspace(0,1,n+1);
    dt = ticks(2)-ticks(1);
    cticks = ticks(1:end-1) + 0.5*dt;

    labels = cell(n,1);
    labels{1} = ['< ', sprintf(fmt, breaks(1))];
    for k = 2:n-1
        labels{k} = [sprintf(fmt, breaks(k-1)),' to ',sprintf(fmt, breaks(k))];
    end
    if n >= 2
        labels{n} = ['> ', sprintf(fmt, breaks(n-1))];
    else
        labels{n} = ['> ', sprintf(fmt, breaks(1))];
    end

    try
        set(hcbar,'Ticks',cticks,'TickLabels',labels);
    catch
    end
end

end
