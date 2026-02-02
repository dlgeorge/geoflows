function [C, is_discrete, meta] = dclaw_resolve_colormap(plotcfg, fieldmeta)
%DCLAW_RESOLVE_COLORMAP Resolve a zcolormap table for mapzcolors / discrete bins.
%
% New schema (preferred):
%   plotcfg.field.colormap
%
% Backward compatible fallbacks:
%   plotcfg.colormap
%   plotcfg.colorbar   (legacy: old code mixed colormap+colorbar)
%
% Returns:
%   C           : Nx4 array [break R G B] for discrete, or Nx3/Nx4 for continuous
%   is_discrete : logical
%   meta        : struct with fields: breaks, tick_label_fmt, source

if nargin < 1, plotcfg = struct(); end
if nargin < 2, fieldmeta = struct(); end

meta = struct('breaks',[], 'tick_label_fmt','%.3g', 'source','');

% ----- pick the colormap config block -----
cmcfg = struct();
if isstruct(plotcfg) && isfield(plotcfg,'field') && isstruct(plotcfg.field) ...
        && isfield(plotcfg.field,'colormap') && isstruct(plotcfg.field.colormap)
    cmcfg = plotcfg.field.colormap;
    meta.source = 'plotcfg.field.colormap';
elseif isfield(plotcfg,'colormap') && isstruct(plotcfg.colormap)
    cmcfg = plotcfg.colormap;    % transitional
    meta.source = 'plotcfg.colormap';
elseif isfield(plotcfg,'colorbar') && isstruct(plotcfg.colorbar)
    cmcfg = plotcfg.colorbar;    % legacy layouts put breaks/cmap here
    meta.source = 'plotcfg.colorbar (legacy)';
else
    C = [];
    is_discrete = false;
    return
end

% ----- discrete? -----
mode = lower(string(getfield_default(cmcfg,'mode','')));
is_discrete = strcmp(mode,'discrete') || logical(getfield_default(cmcfg,'discrete',false));

% tick label format (used by apply_colorbar labeling)
meta.tick_label_fmt = getfield_default(cmcfg,'tick_label_fmt','%.3g');

% breaks precedence:
%   1) explicit cmcfg.breaks
%   2) fieldmeta.breaks (computed/stored by dclaw_compute_field)
breaks = [];
if isfield(cmcfg,'breaks') && ~isempty(cmcfg.breaks)
    breaks = cmcfg.breaks(:);
elseif isfield(fieldmeta,'breaks') && ~isempty(fieldmeta.breaks)
    breaks = fieldmeta.breaks(:);
end
meta.breaks = breaks;

% ----- resolve base cmap source -----
C = [];

% Preferred: cmap_ref (function handle name, e.g. "cmaps.scaled_excess_pressure_bins_v1")
cmap_ref = string(getfield_default(cmcfg,'cmap_ref',''));
if strlength(cmap_ref) > 0
    % If breaks provided and discrete, prefer cmap_ref(breaks)
    if is_discrete && ~isempty(breaks)
        try
            C = feval(char(cmap_ref), breaks);
        catch
            % fallback: call default and then overwrite breaks if shape matches
            C = feval(char(cmap_ref));
            if size(C,1) == numel(breaks) && size(C,2) >= 4
                C(:,1) = breaks;
            else
                error(['dclaw_resolve_colormap: cmap_ref="%s" did not accept breaks, and ' ...
                       'returned size %dx%d; breaks length=%d.'], ...
                      cmap_ref, size(C,1), size(C,2), numel(breaks));
            end
        end
    else
        C = feval(char(cmap_ref));
    end
end

% If no cmap_ref, allow legacy "cmap_var" from base workspace
if isempty(C)
    cmap_var = string(getfield_default(cmcfg,'cmap_var',''));
    if strlength(cmap_var) > 0
        C = evalin('base', char(cmap_var));
    end
end

% Optional: built-in colormap by name (continuous), or your own function returning Nx3
if isempty(C)
    cmap_name = string(getfield_default(cmcfg,'cmap_name',''));
    if strlength(cmap_name) > 0
        % Built-in maps return Nx3; choose N from ncolors or default 256
        ncolors = getfield_default(cmcfg,'ncolors',256);
        try
            C = feval(char(cmap_name), ncolors);
        catch
            % some MATLAB colormaps accept no args
            C = feval(char(cmap_name));
        end
    end
end

% ----- if discrete and we ended up with Nx3, upgrade to Nx4 using breaks -----
if is_discrete
    if isempty(C)
        error('dclaw_resolve_colormap: could not resolve a discrete colormap.');
    end

    if size(C,2) == 3
        if isempty(breaks)
            error(['dclaw_resolve_colormap: discrete mode but no breaks were provided ' ...
                   '(set field.colormap.breaks or use a cmap_ref that returns Nx4).']);
        end
        if size(C,1) ~= numel(breaks)
            error('dclaw_resolve_colormap: Nx3 colormap has %d colors but breaks has %d entries.', ...
                  size(C,1), numel(breaks));
        end
        C = [breaks(:), C];
    elseif size(C,2) >= 4
        % apply breaks override if present
        if ~isempty(breaks)
            if size(C,1) ~= numel(breaks)
                error('dclaw_resolve_colormap: returned Nx4 has %d rows but breaks has %d entries.', ...
                      size(C,1), numel(breaks));
            end
            C(:,1) = breaks;
        end
        C = C(:,1:4);
    else
        error('dclaw_resolve_colormap: unsupported colormap shape %dx%d.', size(C,1), size(C,2));
    end
end

end
