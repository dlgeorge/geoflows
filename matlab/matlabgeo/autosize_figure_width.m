function autosize_figure_width(cfg)
%AUTOSIZE_FIGURE_WIDTH Resize figure width to match map aspect + colorbar.
%
% Rules:
%   - Only runs if cfg.figure.autosize_width == true (default)
%   - If cfg.colorbar.show == false -> NO padding
%   - Else padding from:
%         cfg.colorbar.allow_px
%         cfg.figure.colorbar_allow_px
%         default = 170
%
% Optional clamps:
%   cfg.figure.min_width_px
%   cfg.figure.max_width_px

if ~isstruct(cfg), return; end

% ---- toggle ----
autosize = true;
if isfield(cfg,'figure') && isfield(cfg.figure,'autosize_width') && ~isempty(cfg.figure.autosize_width)
    autosize = logical(cfg.figure.autosize_width);
end
if ~autosize, return; end

% ---- require extent ----
if ~isfield(cfg,'extent') || ~all(isfield(cfg.extent, {'xmin','ymin','xmax','ymax'}))
    return
end

x1 = cfg.extent.xmin;  x2 = cfg.extent.xmax;
y1 = cfg.extent.ymin;  y2 = cfg.extent.ymax;

W = x2 - x1;
H = y2 - y1;
if ~isfinite(W) || ~isfinite(H) || H <= 0
    return
end

map_aspect = W / H;   % data width/height

% ---- colorbar padding logic ----
Wcb = 0;   % default: NO padding

if isfield(cfg,'colorbar') && isstruct(cfg.colorbar)
    if getfield_default(cfg.colorbar,'show',false)
        % colorbar ON → add padding
        if isfield(cfg.colorbar,'allow_px') && ~isempty(cfg.colorbar.allow_px)
            Wcb = cfg.colorbar.allow_px;
        elseif isfield(cfg,'figure') && isfield(cfg.figure,'colorbar_allow_px') ...
                && ~isempty(cfg.figure.colorbar_allow_px)
            Wcb = cfg.figure.colorbar_allow_px;
        else
            Wcb = 170;
        end
    end
elseif isfield(cfg,'figure') && isfield(cfg.figure,'colorbar_allow_px')
    % legacy fallback (no colorbar block but figure allows padding)
    Wcb = cfg.figure.colorbar_allow_px;
end

if ~isfinite(Wcb), Wcb = 0; end

% ---- resize figure ----
fig = gcf;
set(fig,'Units','pixels');
pos = get(fig,'Position');   % [x y w h]

Hfig = pos(4);
newW = round(Hfig * map_aspect + Wcb);

% ---- optional clamps ----
if isfield(cfg,'figure')
    if isfield(cfg.figure,'min_width_px') && ~isempty(cfg.figure.min_width_px)
        newW = max(newW, round(cfg.figure.min_width_px));
    end
    if isfield(cfg.figure,'max_width_px') && ~isempty(cfg.figure.max_width_px)
        newW = min(newW, round(cfg.figure.max_width_px));
    end
end

% keep LEFT edge fixed
pos(3) = newW;
set(fig,'Position',pos);
end


% ---------------- helper ----------------
function v = getfield_default(s, name, dflt)
if isstruct(s) && isfield(s,name) && ~isempty(s.(name))
    v = s.(name);
else
    v = dflt;
end
end
