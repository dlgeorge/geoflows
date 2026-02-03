function hcbar = apply_colorbar(plotcfg, hsurf)
%APPLY_COLORBAR (PlotType=15 clean)
%
% Schema:
%   plotcfg.field.colorbar
%   plotcfg.field.colormap  (only used to format discrete tick labels)
%
% Returns colorbar handle or [].

hcbar = [];

if nargin < 1 || ~isstruct(plotcfg)
    return
end
if ~isfield(plotcfg,'field') || ~isstruct(plotcfg.field)
    return
end
if ~isfield(plotcfg.field,'colorbar') || ~isstruct(plotcfg.field.colorbar)
    return
end

cbcfg = plotcfg.field.colorbar;

if ~logical(getfield_default(cbcfg,'show',false))
    return
end

% parent axes
ax = [];
try
    if nargin >= 2 && ~isempty(hsurf) && isprop(hsurf,'Parent')
        ax = hsurf.Parent;
    end
catch
end
if isempty(ax), ax = gca; end

% create
try
    hcbar = colorbar(ax);
catch ME
    warning('apply_colorbar: failed to create colorbar: %s', ME.message);
    hcbar = [];
    return
end

% format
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

% Discrete tick labels if applicable
fieldmeta = struct();
try, fieldmeta = evalin('base','fieldmeta'); catch, end

try
    [C, is_discrete, meta] = dclaw_resolve_colormap(plotcfg, fieldmeta);
catch
    C = []; is_discrete = false; meta = struct('tick_label_fmt','%.3g');
end

if is_discrete && ~isempty(C) && size(C,2)==4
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
    labels{n} = ['> ', sprintf(fmt, breaks(max(1,n-1)))];

    try
        set(hcbar,'Ticks',cticks,'TickLabels',labels);
    catch
    end
end

end
