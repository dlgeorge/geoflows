function F = dclaw_compute_field(data, mx, my, xedge, yedge, mq, plotcfg.plotcache)
%DCLAW_COMPUTE_FIELD Compute the scalar field used to color the flow surface.
%
% Inputs:
%   data    : (mx*my) x meqn array ( already transposed in plotframe2)
%   mx,my   : grid dims
%   xedge,yedge : edges (optional here; kept for future slope/coords-based fields)
%   mq      : integer index into q columns
%   plotcfg : struct from JSON (optional)
%
% Output struct F:
%   F.Z        : (mx+1) x (my+1) field for coloring (augmented edges)
%   F.name     : canonical field name (string)
%   F.source   : description string for provenance
%   F.units    : optional string (may be '')
%   F.breaks   : optional numeric vector (may be [])
%   F.is_discrete : logical (default false)

if nargin < 7, plotcfg = struct(); end

meqnS = size(data);
meqn  = meqnS(2);
neta  = meqn;

% --- base state (literal dclaw) ---
h  = reshape(data(:,1),mx,my);
hu = reshape(data(:,2),mx,my);
hv = reshape(data(:,3),mx,my);
hm = reshape(data(:,4),mx,my);
p  = reshape(data(:,5),mx,my);

eta  = reshape(data(:,neta),mx,my);
topo = reshape(data(:,neta)-data(:,1),mx,my);

% edge-augmented helper
h2  = aug_edges(h);
hu2 = aug_edges(hu);
hv2 = aug_edges(hv);
hm2 = aug_edges(hm);
p2  = aug_edges(p);

eps_h = params.eps_h;

sv = hm ./ max(h, eps_h);
sv = max(0, min(1, sv));   % clamp to [0,1]

rho = sv * params.rho_s + (1 - sv) * params.rho_f;


% derived helper state you already like
%sv  = hm2 ./ h2;
%rho = 2700.0*sv + 1000.0*(1.0 - sv);

% --- determine requested field ---
fieldcfg = struct();
if isstruct(plotcfg) && isfield(plotcfg,'field') && isstruct(plotcfg.field)
    fieldcfg = plotcfg.field;
end

% default: literal mq
fname = "mq";
if isfield(fieldcfg,'name') && ~isempty(fieldcfg.name)
    fname = lower(string(fieldcfg.name));
end

F = struct();
F.units = '';
F.breaks = [];
F.is_discrete = false;

switch fname
    case "mq"
        qraw = zeros(mx,my);
        if isnumeric(mq) && isfinite(mq) && mq>=1 && mq<=meqn
            qraw = reshape(data(:,mq),mx,my);
        end
        F.Z = aug_edges(qraw);
        F.name = "mq";
        F.source = sprintf('mq=%d', mq);

    case "velocity_norm"
        F.Z = sqrt((hu2./h2).^2 + (hv2./h2).^2);
        F.name = "velocity_norm";
        F.source = 'derived: velocity_norm = sqrt((hu/h)^2+(hv/h)^2)';
        F.units = 'm/s';

    case "velocity_x"
        F.Z = (hu2./h2);
        F.name = "velocity_x";
        F.source = 'derived: velocity_x = hu/h';
        F.units = 'm/s';

    case "velocity_y"
        F.Z = (hv2./h2);
        F.name = "velocity_y";
        F.source = 'derived: velocity_y = hv/h';
        F.units = 'm/s';

    case "solid_volume_fraction"
        F.Z = sv;
        F.name = "solid_volume_fraction";
        F.source = 'derived: sv = hm/h';
        F.units = '';

    case "scaled_excess_pressure"
        % default params, overridable in JSON field block
        rho_f = getfield_default(fieldcfg,'rho_f',1000.0);
        g     = getfield_default(fieldcfg,'g',9.81);

        denom = (rho - rho_f).*g.*h2;
        F.Z = (p2 - rho_f*g.*h2) ./ denom;

        F.name = "scaled_excess_pressure";
        F.source = 'derived: (p-rho_f*g*h)/((rho-rho_f)*g*h)';
        F.units = '';

    otherwise
        warning('dclaw_compute_field: unknown field.name="%s" (using literal mq)', fname);
        qraw = reshape(data(:,mq),mx,my);
        F.Z = aug_edges(qraw);
        F.name = "mq";
        F.source = sprintf('mq=%d', mq);
end

% Optional: field-driven discrete breaks/labels can live under plotcfg.colorbar
% We *only* compute/store breaks here if you put them in plotcfg.field.breaks (or colorbar.breaks).
b = [];
if isfield(fieldcfg,'breaks') && ~isempty(fieldcfg.breaks)
    b = fieldcfg.breaks;
elseif isfield(plotcfg,'colorbar') && isstruct(plotcfg.colorbar) && isfield(plotcfg.colorbar,'breaks') ...
        && ~isempty(plotcfg.colorbar.breaks)
    b = plotcfg.colorbar.breaks;
end
if ~isempty(b)
    F.breaks = b(:)';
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
