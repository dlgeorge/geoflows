function apply_lighting_cfg(plotcfg)
% apply_lighting_cfg  Apply lighting/material settings (optional JSON override).
%
% Defaults reproduce PlotType=13 look:
%   camlight left; lighting gouraud; material dull

% Defaults:
enabled  = true;
campos   = 'left';
lmodel   = 'gouraud';
mmat     = 'dull';

% Override from plotcfg.lighting if present:
if isstruct(plotcfg) && isfield(plotcfg,'lighting') && isstruct(plotcfg.lighting)
    L = plotcfg.lighting;
    if isfield(L,'enabled') && ~isempty(L.enabled), enabled = logical(L.enabled); end
    if isfield(L,'lighting') && ~isempty(L.lighting), lmodel = char(string(L.lighting)); end
    if isfield(L,'material') && ~isempty(L.material), mmat = char(string(L.material)); end
    if isfield(L,'camlight') && isstruct(L.camlight) && isfield(L.camlight,'position') && ~isempty(L.camlight.position)
        campos = char(string(L.camlight.position));
    end
end

if ~enabled
    % remove lights (optional)
    try, delete(findall(gcf,'Type','light')); catch, end
    return
end

% Avoid accumulating lights across frames:
try, delete(findall(gcf,'Type','light')); catch, end

% Apply:
try, camlight(campos); catch, camlight left; end
try, lighting(lmodel); catch, lighting gouraud; end
try, material(mmat); catch, material dull; end
end
