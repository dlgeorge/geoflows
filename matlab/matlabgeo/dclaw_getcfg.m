function v = dclaw_getcfg(cfg, path, default)
%DCLAW_GETCFG Safe nested get using dot-separated path.
% Example: dclaw_getcfg(plotcfg,'field.colorbar.show',false)

if nargin < 3, default = []; end
v = default;

if ~isstruct(cfg) || isempty(path)
    return
end

parts = strsplit(char(path), '.');
cur = cfg;
for i = 1:numel(parts)
    p = parts{i};
    if ~isstruct(cur) || ~isfield(cur,p)
        v = default;
        return
    end
    cur = cur.(p);
end
v = cur;
end
