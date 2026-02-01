function [C, is_discrete] = dclaw_resolve_colormap(plotcfg, fieldmeta)
%DCLAW_RESOLVE_COLORMAP Resolve colormap matrix C and discrete flag.
%
% Returns:
%   C          : Nx4 (discrete) or Mx3 (continuous) colormap specification
%   is_discrete: logical

cb = getfield_default(plotcfg,'colorbar',struct());
is_discrete = logical(getfield_default(cb,'discrete',false));

% ---- breaks override precedence ----
% 1) cfg.colorbar.breaks
% 2) fieldmeta.breaks (computed by dclaw_compute_field)
breaks_override = [];
if isfield(cb,'breaks') && ~isempty(cb.breaks)
    breaks_override = cb.breaks(:);
elseif nargin >= 2 && isstruct(fieldmeta) && isfield(fieldmeta,'breaks') && ~isempty(fieldmeta.breaks)
    breaks_override = fieldmeta.breaks(:);
end

C = [];
used_cmapfun = false;

% ---- resolve C from named cmap function ----
if isfield(cb,'cmap') && ~isempty(cb.cmap)
    used_cmapfun = true;

    cmapfun = cb.cmap;
    % allow string/scalar string/char
    if isstring(cmapfun), cmapfun = char(cmapfun); end

    if is_discrete && ~isempty(breaks_override)
        % Prefer passing breaks to the cmap function
        try
            C = feval(cmapfun, breaks_override);
        catch
            % Fallback: call default cmap and override breaks if sizes match
            C = feval(cmapfun);
            if size(C,2) >= 4 && size(C,1) == numel(breaks_override)
                C(:,1) = breaks_override;
            else
                error(['colorbar.breaks length (%d) does not match cmap size (%d). ' ...
                       'Either adjust breaks or update cmap to accept breaks.'], ...
                      numel(breaks_override), size(C,1));
            end
        end
    else
        C = feval(cmapfun);
    end

% ---- legacy support: evaluate matrix in base workspace ----
elseif isfield(cb,'cmap_var') && ~isempty(cb.cmap_var)
    cmapvar = cb.cmap_var;
    if isstring(cmapvar), cmapvar = char(cmapvar); end
    C = evalin('base', cmapvar);

else
    return
end

% ---- If C came from cmap_var, optionally apply breaks override here ----
% (Do NOT do this for cmapfun, because cmapfun already had the chance to honor breaks.)
if ~used_cmapfun && is_discrete && ~isempty(breaks_override)
    if size(C,2) < 4
        error('Discrete colormap requires Nx4 matrix [break R G B], got %dx%d.', size(C,1), size(C,2));
    end
    if size(C,1) ~= numel(breaks_override)
        error('colorbar.breaks length (%d) does not match cmap size (%d).', ...
              numel(breaks_override), size(C,1));
    end
    C(:,1) = breaks_override;
end

end
