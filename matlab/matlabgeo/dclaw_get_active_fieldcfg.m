function fieldcfg = dclaw_get_active_fieldcfg(plotcfg)
% Return active field preset config from plotcfg.field.active/presets.

if ~isstruct(plotcfg) || ~isfield(plotcfg,'field') || ~isstruct(plotcfg.field)
    error('dclaw_get_active_fieldcfg: missing plotcfg.field');
end

F = plotcfg.field;

if ~isfield(F,'active') || isempty(F.active)
    error('dclaw_get_active_fieldcfg: missing plotcfg.field.active');
end
active = char(string(F.active));

if ~isfield(F,'presets') || ~isstruct(F.presets)
    error('dclaw_get_active_fieldcfg: missing plotcfg.field.presets');
end
if ~isfield(F.presets, active) || ~isstruct(F.presets.(active))
    error('dclaw_get_active_fieldcfg: preset "%s" not found', active);
end

fieldcfg = F.presets.(active);

% required:
if ~isfield(fieldcfg,'name') || isempty(fieldcfg.name)
    error('dclaw_get_active_fieldcfg: preset "%s" missing required "name"', active);
end
end

