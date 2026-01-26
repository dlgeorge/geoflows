function hcbar = apply_colorbar(cfg, hsurf)
%APPLY_COLORBAR Create/format colorbar using cfg.colorbar.
% Returns handle (or [] if none).

hcbar = [];

if ~isstruct(cfg) || ~isfield(cfg,'colorbar') || ~isstruct(cfg.colorbar)
    return
end

cb = cfg.colorbar;
if ~isfield(cb,'show') || ~logical(cb.show)
    return
end

% Determine parent axes
parent_mode = 'hsurf_parent';
if isfield(cb,'parent') && ~isempty(cb.parent)
    parent_mode = cb.parent;
end

switch lower(char(string(parent_mode)))
    case 'gca'
        ax = gca;
    otherwise
        try
            ax = hsurf.Parent;
        catch
            ax = gca;
        end
end

% discrete?
is_discrete = isfield(cb,'discrete') && ~isempty(cb.discrete) && logical(cb.discrete);

% cmap if needed
cmap = [];
if is_discrete
    if isfield(cb,'cmap_var') && ~isempty(cb.cmap_var)
        try
            cmap = evalin('base', cb.cmap_var);
        catch
            warning('apply_colorbar: could not eval cmap_var="%s". Using current colormap.', cb.cmap_var);
            cmap = colormap(ax);
        end
    else
        cmap = colormap(ax);
    end
end

% Create colorbar
try
    if is_discrete && exist('colorbar_discrete','file') == 2
        hcbar = colorbar_discrete(cmap, ax);
    else
        hcbar = colorbar(ax);
    end
catch ME
    warning('apply_colorbar: failed to create colorbar: %s', ME.message);
    hcbar = [];
    return
end

% Format
if isfield(cb,'location') && ~isempty(cb.location)
    try, set(hcbar,'Location',cb.location); catch, end
end
if isfield(cb,'font_size') && ~isempty(cb.font_size)
    try, set(hcbar,'FontSize',cb.font_size); catch, end
end
if isfield(cb,'label') && ~isempty(cb.label)
    try, ylabel(hcbar, cb.label); catch, end
end
end
