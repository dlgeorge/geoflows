function [C, is_discrete] = dclaw_resolve_colormap(plotcfg, fieldmeta)
%DCLAW_RESOLVE_COLORMAP Return colormap matrix for PlotType=15.
%
% Priority:
%  1) plotcfg.colorbar.cmap_ref (e.g. "cmaps.depth_bins_v1")
%  2) plotcfg.colorbar.cmap_var (legacy bridge; evalin base)
%  3) if fieldmeta.breaks present and plotcfg.colorbar.breaks omitted, still discrete
%  4) fallback: parula(256)

C = [];
is_discrete = false;

cb = struct();
if isstruct(plotcfg) && isfield(plotcfg,'colorbar') && isstruct(plotcfg.colorbar)
    cb = plotcfg.colorbar;
end

% discrete requested?
if isfield(cb,'discrete') && ~isempty(cb.discrete)
    is_discrete = logical(cb.discrete);
end

% breaks can imply discrete even if user forgot discrete=true
if isfield(fieldmeta,'breaks') && ~isempty(fieldmeta.breaks)
    is_discrete = true;
end
if isfield(cb,'breaks') && ~isempty(cb.breaks)
    is_discrete = true;
end

% 1) cmap_ref -> call function by name (package-friendly)
if isfield(cb,'cmap_ref') && ~isempty(cb.cmap_ref)
    ref = char(string(cb.cmap_ref));
    try
        f = str2func(ref);
        C = f();
        return
    catch ME
        warning('dclaw_resolve_colormap: failed cmap_ref "%s": %s', ref, ME.message);
    end
end

% 2) cmap_var (legacy bridge; optional)
if isfield(cb,'cmap_var') && ~isempty(cb.cmap_var)
    try
        C = evalin('base', cb.cmap_var);
        return
    catch
    end
end

% 3) fallback builtin
C = parula(256);
end
