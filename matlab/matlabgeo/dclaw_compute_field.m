function F = dclaw_compute_field(data, mx, my, xedge, yedge, mq, plotcfg, plotcache)
%DCLAW_COMPUTE_FIELD Compute scalar field used to color the flow surface.
%
% Supports either:
%   (A) plotcfg.field.name = "scaled_excess_pressure" (legacy single-field)
%   (B) plotcfg.field.active + plotcfg.field.presets.<key> (recommended)
%
% In preset mode, if preset.name=="mq" you may also set preset.mq to pick
% the literal column used for coloring (depth, pressure, etc).

% ---- defaults ----
if nargin < 7 || isempty(plotcfg),   plotcfg = struct();   end
if nargin < 8 || isempty(plotcache), plotcache = struct(); end

F = struct('Z',[],'name',"",'source',"",'units','', 'breaks',[],'is_discrete',false);

meqn = size(data,2);

% -------------------------------------------------------------------------
% params: prefer plotcache.params, fallback to plotcfg.params
% -------------------------------------------------------------------------
params = struct();
if isfield(plotcache,'params') && isstruct(plotcache.params)
    params = plotcache.params;
elseif isfield(plotcfg,'params') && isstruct(plotcfg.params)
    params = plotcfg.params;
end

rho_f = getfield_default(params,'rho_f',1000.0);
rho_s = getfield_default(params,'rho_s',2700.0);
g     = getfield_default(params,'g',9.81);
eps_h = getfield_default(params,'eps_h',1e-3);
eta_0 = getfield_default(params,'eta_0',0.0);

% A separate epsilon for denominators in non-length units (optional)
eps_den = getfield_default(params,'eps_den',1e-12);

% -------------------------------------------------------------------------
% select field configuration (supports active+presets)
% -------------------------------------------------------------------------
[fieldcfg, colormapcfg, active_key] = select_active_field(plotcfg);

% field name
fname = "mq";
if isfield(fieldcfg,'name') && ~isempty(fieldcfg.name)
    fname = lower(string(fieldcfg.name));
end

% If the active field is literal mq, allow preset to override mq
mq_field = mq;
if fname == "mq" && isfield(fieldcfg,'mq') && ~isempty(fieldcfg.mq)
    mq_field = fieldcfg.mq;
end

% -------------------------------------------------------------------------
% base state (literal D-Claw columns), then dry-zero for plotting robustness
% -------------------------------------------------------------------------
h  = reshape(data(:,1),mx,my);
hu = reshape(data(:,2),mx,my);
hv = reshape(data(:,3),mx,my);
hm = reshape(data(:,4),mx,my);
p  = reshape(data(:,5),mx,my);
h_eroded = reshape(data(:,5),mx,my);
eta = reshape(data(:,meqn),mx,my);
b = eta - h;


dry = (h < eps_h) | ~isfinite(h);

h(dry)  = 0;
hu(dry) = 0;
hv(dry) = 0;
hm(dry) = 0;
p(dry)  = 0;

% augmented edges (mx+1 by my+1)
h2  = aug_edges(h);
hu2 = aug_edges(hu);
hv2 = aug_edges(hv);
hm2 = aug_edges(hm);
p2  = aug_edges(p);
eta2= aug_edges(eta);
b2  = aug_edges(b);

% derived: sv, rho (cell-centered then augmented)
sv  = hm ./ max(h, eps_h);
sv  = max(0, min(1, sv));
rho = sv .* rho_s + (1 - sv) .* rho_f;

sv2  = aug_edges(sv);
rho2 = aug_edges(rho);

% -------------------------------------------------------------------------
% compute requested field
% -------------------------------------------------------------------------
switch fname
    case "mq"
        if isnumeric(mq_field) && isfinite(mq_field) && mq_field>=1 && mq_field<=meqn
            % Use the dry-zeroed versions when mq refers to known conserved vars
            if mq_field == 1
                qraw = h;
            elseif mq_field == 2
                qraw = hu;
            elseif mq_field == 3
                qraw = hv;
            elseif mq_field == 4
                qraw = hm;
            elseif mq_field == 5
                qraw = p;
            else
                % fall back to raw column for other indices; still mask dry to 0
                qraw = reshape(data(:,mq_field),mx,my);
                qraw(dry) = 0;
            end
        else
            qraw = zeros(mx,my);
        end
        F.Z = aug_edges(qraw);
        F.name = "mq";
        if ~isempty(active_key)
            F.source = sprintf('preset "%s": mq=%d (literal q-column)', active_key, mq_field);
        else
            F.source = sprintf('mq=%d (literal q-column)', mq_field);
        end

    case {"depth","h"}
        F.Z = h2;
        F.name = "depth";
        F.source = 'convenience: h or mq=1';

    case {"surface_elevation","eta"}
        F.Z = eta2-eta_0;
        F.name = "surface_elevation";
        F.source = 'derived: eta-eta_0';

    case "velocity_norm"
        denom = max(h2, eps_h);
        F.Z = sqrt((hu2./denom).^2 + (hv2./denom).^2);
        F.name = "velocity_norm";
        F.source = 'derived: sqrt((hu/h)^2 + (hv/h)^2)';
        F.units = 'm/s';

    case "velocity_x"
        denom = max(h2, eps_h);
        F.Z = hu2 ./ denom;
        F.name = "velocity_x";
        F.source = 'derived: hu/h';
        F.units = 'm/s';

    case "velocity_y"
        denom = max(h2, eps_h);
        F.Z = hv2 ./ denom;
        F.name = "velocity_y";
        F.source = 'derived: hv/h';
        F.units = 'm/s';

    case {"solid_volume_fraction","sv"}
        F.Z = sv2;
        F.name = "solid_volume_fraction";
        F.source = 'derived: sv = hm/h';

    case "scaled_excess_pressure"
        % (p - rho_f g h) / ((rho - rho_f) g h)
        num = p2 - rho_f * g .* h2;
        den = (rho2 - rho_f) .* g .* h2;

        % avoid blow-ups where rho≈rho_f or h≈0
        den = sign(den) .* max(abs(den), eps_den);

        F.Z = num ./ den;
        F.name = "scaled_excess_pressure";
        F.source = 'derived: (p-rho_f*g*h)/((rho-rho_f)*g*h)';

    otherwise
        warning('dclaw_compute_field: unknown field.name="%s" (falling back to mq)', fname);
        qraw = reshape(data(:,mq),mx,my);
        qraw(dry) = 0;
        F.Z = aug_edges(qraw);
        F.name = "mq";
        F.source = sprintf('mq=%d (literal q-column)', mq);
end

% -------------------------------------------------------------------------
% breaks: PlotType=15 clean place is field.colormap.breaks (or preset colormap)
% -------------------------------------------------------------------------
b = [];
if isstruct(colormapcfg) && isfield(colormapcfg,'breaks') && ~isempty(colormapcfg.breaks)
    b = colormapcfg.breaks;
end

if ~isempty(b)
    F.breaks = b(:)';     % row
    F.is_discrete = true; % your resolver will still decide mode; this is metadata
end

end

% ======================================================================
% helpers
% ======================================================================

function [fieldcfg, colormapcfg, active_key] = select_active_field(plotcfg)
% Return the chosen fieldcfg and its colormap sub-struct.
active_key = '';

fieldcfg = struct();
colormapcfg = struct();

if ~isstruct(plotcfg) || ~isfield(plotcfg,'field') || ~isstruct(plotcfg.field)
    return
end

F = plotcfg.field;

% Preset mode?
if isfield(F,'active') && ~isempty(F.active) && isfield(F,'presets') && isstruct(F.presets)
    active_key = char(string(F.active));
    if isfield(F.presets, active_key) && isstruct(F.presets.(active_key))
        fieldcfg = F.presets.(active_key);
    else
        error('dclaw_compute_field: field.active="%s" not found in field.presets', active_key);
    end
else
    % Single-field mode: fieldcfg is plotcfg.field itself
    fieldcfg = F;
end

% colormap config lives under the chosen fieldcfg, if present
if isfield(fieldcfg,'colormap') && isstruct(fieldcfg.colormap)
    colormapcfg = fieldcfg.colormap;
end
end

function A2 = aug_edges(A)
[mx,my] = size(A);
A2 = zeros(mx+1,my+1);
A2(1:mx,1:my) = A;
A2(:,my+1) = A2(:,my);
A2(mx+1,:) = A2(mx,:);
end

function v = getfield_default(s, name, dflt)
if isstruct(s) && isfield(s,name) && ~isempty(s.(name))
    v = s.(name);
else
    v = dflt;
end
end
