function F = dclaw_compute_field(data, mx, my, xedge, yedge, mq, plotcfg, plotcache)
%DCLAW_COMPUTE_FIELD Compute scalar field used to color the flow surface.
%
% Inputs:
%   data      : (mx*my) x meqn array (already transposed in plotframe2)
%   mx,my     : grid dims
%   xedge,yedge : edges (currently unused; kept for future coord-based fields)
%   mq        : integer index into q columns (literal D-Claw columns)
%   plotcfg   : struct from JSON (optional)
%   plotcache : struct from setprob caches (optional; preferred for params)
%
% Output struct F:
%   F.Z          : (mx+1) x (my+1) coloring field (edge-augmented)
%   F.name       : canonical field name (string)
%   F.source     : provenance string
%   F.units      : units string (may be '')
%   F.breaks     : vector of breaks (may be [])
%   F.is_discrete: logical

% ---- defaults ----
if nargin < 7 || isempty(plotcfg),   plotcfg = struct();   end
if nargin < 8 || isempty(plotcache), plotcache = struct(); end
F = struct('Z',[],'name',"",'source',"",'units','', 'breaks',[],'is_discrete',false);

meqn  = size(data,2);
neta  = meqn;

% ---- base state (literal D-Claw columns) ----
h  = reshape(data(:,1),mx,my);
hu = reshape(data(:,2),mx,my);
hv = reshape(data(:,3),mx,my);
hm = reshape(data(:,4),mx,my);
p  = reshape(data(:,5),mx,my);

% ---- dry mask (cell-centered) ----
dry = (h < eps_h) | ~isfinite(h);

% zero out conserved quantities on dry cells (prevents div-by-zero + junk)
h(dry)  = 0;
hu(dry) = 0;
hv(dry) = 0;
hm(dry) = 0;
p(dry)  = 0;


% (eta/topo here if you ever need them for a derived field)
% eta  = reshape(data(:,neta),mx,my);
% topo = reshape(data(:,neta)-data(:,1),mx,my);

% ---- params: prefer plotcache.params, fallback to plotcfg.params ----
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

% ---- augmented edges (mx+1 by my+1) ----
h2  = aug_edges(h);
hu2 = aug_edges(hu);
hv2 = aug_edges(hv);
hm2 = aug_edges(hm);
p2  = aug_edges(p);

% ---- derived state: sv, rho (both augmented for consistent algebra) ----
sv  = hm ./ max(h, eps_h);     % mx-by-my
sv  = max(0, min(1, sv));      % clamp for robustness in plotting
rho = sv .* rho_s + (1 - sv) .* rho_f;   % mx-by-my

sv2  = aug_edges(sv);
rho2 = aug_edges(rho);

% ---- which field? ----
fieldcfg = struct();
if isfield(plotcfg,'field') && isstruct(plotcfg.field)
    fieldcfg = plotcfg.field;
end

fname = "mq";
if isfield(fieldcfg,'name') && ~isempty(fieldcfg.name)
    fname = lower(string(fieldcfg.name));
end

switch fname
    case "mq"
        if isnumeric(mq) && isfinite(mq) && mq>=1 && mq<=meqn
            qraw = reshape(data(:,mq),mx,my);
        else
            qraw = zeros(mx,my);
        end
        F.Z = aug_edges(qraw);
        F.name = "mq";
        F.source = sprintf('mq=%d (literal q-column)', mq);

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
        F.units = '';

    case "scaled_excess_pressure"
        % scaled excess pressure: (p - rho_f g h) / ((rho - rho_f) g h)
        num = p2 - rho_f * g .* h2;
        den = (rho2 - rho_f) * g .* h2;

        den = sign(den) .* max(abs(den), eps_h);   % avoid blow-ups
        F.Z = num ./ den;

        F.name = "scaled_excess_pressure";
        F.source = 'derived: (p-rho_f*g*h)/((rho-rho_f)*g*h)';
        F.units = '';

    otherwise
        warning('dclaw_compute_field: unknown field.name="%s" (falling back to mq)', fname);
        qraw = reshape(data(:,mq),mx,my);
        F.Z = aug_edges(qraw);
        F.name = "mq";
        F.source = sprintf('mq=%d (literal q-column)', mq);
end

% ---- optional discrete breaks ----
b = [];
if isfield(fieldcfg,'breaks') && ~isempty(fieldcfg.breaks)
    b = fieldcfg.breaks;
elseif isfield(plotcfg,'colorbar') && isstruct(plotcfg.colorbar) && ...
        isfield(plotcfg.colorbar,'breaks') && ~isempty(plotcfg.colorbar.breaks)
    b = plotcfg.colorbar.breaks;
end

if ~isempty(b)
    F.breaks = b(:)';          % row vector
    F.is_discrete = true;
end

end

% -------------------------------------------------------------------------

function A2 = aug_edges(A)
% Extend mx-by-my array to (mx+1)-by-(my+1) by repeating last row/col.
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
