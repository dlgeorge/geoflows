function [C, is_discrete, meta] = dclaw_resolve_colormap(plotcfg, fieldmeta)
    %DC LAW_RESOLVE_COLORMAP  Resolve colormap for PlotType=15.
    %
    % Discrete PlotType=15 semantics:
    %   - "breaks" are INTERIOR bin edges (length n)
    %   - number of bins = n + 1
    %   - This function RETURNS one row per BIN:
    %         C : (n+1)-by-4  [zrep  R  G  B]
    %     where zrep are representative values for each bin (monotone).
    %
    % Back-compat:
    %   - If a discrete cmap function returns n-by-4 "break-colored" rows
    %     [break R G B], we convert to (n+1)-by-4 bin-colored rows.
    
    if nargin < 1, plotcfg = struct(); end
    if nargin < 2, fieldmeta = struct(); end
    
    meta = struct('breaks',[],'tick_label_fmt','%.3g');
    
    % --- active field cfg ---
    fieldcfg = dclaw_get_active_fieldcfg(plotcfg);
    
    if ~isfield(fieldcfg,'colormap') || ~isstruct(fieldcfg.colormap)
        error('dclaw_resolve_colormap: active preset missing "colormap".');
    end
    cmcfg = fieldcfg.colormap;
    
    mode = lower(string(getfield_default(cmcfg,'mode','continuous')));
    is_discrete = strcmp(mode,'discrete');
    
    % tick label fmt
    if isfield(cmcfg,'tick_label_fmt') && ~isempty(cmcfg.tick_label_fmt)
        meta.tick_label_fmt = char(string(cmcfg.tick_label_fmt));
    end
    
    % --- breaks precedence (interior edges) ---
    breaks = [];
    if isfield(cmcfg,'breaks') && ~isempty(cmcfg.breaks)
        breaks = cmcfg.breaks(:);
    elseif isfield(fieldmeta,'breaks') && ~isempty(fieldmeta.breaks)
        breaks = fieldmeta.breaks(:);
    end
    breaks = breaks(:);
    meta.breaks = breaks;
    
    % --- cmap_ref required ---
    cmap_ref = string(getfield_default(cmcfg,'cmap_ref',''));
    if strlength(cmap_ref) == 0
        error('dclaw_resolve_colormap: colormap.cmap_ref is required.');
    end

    % ---- FAST PATH CACHE ----
    persistent last_key last_C last_is_discrete last_meta
    key = sprintf('%s|%s|%s', char(cmap_ref), char(mode), mat2str(double(breaks(:).'), 16));

    if ~isempty(last_key) && strcmp(key, last_key)
        C = last_C;
        is_discrete = last_is_discrete;
        meta = last_meta;
        return
    end

    
    % -------------------------------------------------------------------------
    % Call cmap
    % -------------------------------------------------------------------------
    if is_discrete
        if isempty(breaks)
            error('dclaw_resolve_colormap: discrete mode requires colormap.breaks (interior edges).');
        end
        %Craw = feval(char(cmap_ref), breaks);
        % Call discrete cmap function. Support optional signature:
        %   f(breaks) or f(breaks, plotcfg, fieldcfg)
        try
            Craw = feval(char(cmap_ref), breaks, plotcfg, fieldcfg);
        catch ME
            % Back-compat: old signature f(breaks)
            Craw = feval(char(cmap_ref), breaks);
        end

    else
        C = feval(char(cmap_ref));
        % validate continuous
        if isempty(C) || ~isnumeric(C) || ~(size(C,2)==3 || size(C,2)==4)
            error('dclaw_resolve_colormap: "%s" must return Nx3 [R G B] or Nx4 [z R G B].', cmap_ref);
        end
        return
    end
    
    % -------------------------------------------------------------------------
    % Validate discrete return & normalize to BIN-COLORED (n+1 rows)
    % -------------------------------------------------------------------------
    if isempty(Craw) || ~isnumeric(Craw) || size(Craw,2) ~= 4
        error('dclaw_resolve_colormap: discrete "%s" must return Nx4.', cmap_ref);
    end
    
    n = numel(breaks);
    nbins = n + 1;
    
    if size(Craw,1) == nbins
        % Preferred: already one row per bin [zrep R G B]
        C = Craw;
    
    elseif size(Craw,1) == n
        % Legacy: one row per break [break R G B] -> convert
        warning('dclaw_resolve_colormap: "%s" returned %d rows (break-colors). Converting to %d bin-colors.', ...
            char(cmap_ref), n, nbins);
    
        C = break_colors_to_bin_colors(Craw, breaks);
    
    else
        error('dclaw_resolve_colormap: breaks length=%d implies nbins=%d, but "%s" returned %d rows.', ...
            n, nbins, char(cmap_ref), size(Craw,1));
    end
    
    % Ensure zrep is strictly increasing (not required by our bin mapper, but
    % helpful for any legacy uses that still feed C into mapzcolors)
    C(:,1) = enforce_monotone(C(:,1));
    
    % ---- update cache ----
    last_key = key;
    last_C = C;
    last_is_discrete = is_discrete;
    last_meta = meta;


    end
    
    % =========================================================================
    % Helpers
    % =========================================================================
    function Cbin = break_colors_to_bin_colors(Cbreak, breaks)
    % Convert n-by-4 [break R G B] to (n+1)-by-4 [zrep R G B].
    %
    % Representative z-values (zrep):
    %   bin 1   : breaks(1) - delta
    %   bin k   : midpoint(breaks(k-1), breaks(k)) for k=2..n
    %   bin end : breaks(end) + delta
    %
    % Bin colors:
    %   bin 1   : color at first break
    %   bin k   : average of adjacent break colors for interior bins
    %   bin end : color at last break
    
    breaks = breaks(:);
    n = numel(breaks);
    nbins = n + 1;
    
    % choose a delta that is scale-aware
    if n == 1
        delta = max(1, 0.5*abs(breaks(1)));
    else
        delta = 0.5*min(diff(breaks));
        if ~isfinite(delta) || delta <= 0
            delta = 1;
        end
    end
    
    zrep = zeros(nbins,1);
    zrep(1) = breaks(1) - delta;
    for k = 2:n
        zrep(k) = 0.5*(breaks(k-1) + breaks(k));
    end
    zrep(nbins) = breaks(end) + delta;
    
    rgb = Cbreak(:,2:4);
    
    bin_rgb = zeros(nbins,3);
    bin_rgb(1,:) = rgb(1,:);
    for k = 2:n
        bin_rgb(k,:) = 0.5*(rgb(k-1,:) + rgb(k,:));
    end
    bin_rgb(nbins,:) = rgb(end,:);
    
    Cbin = [zrep, bin_rgb];
    end
    
    function x = enforce_monotone(x)
    x = x(:);
    for k = 2:numel(x)
        if ~(x(k) > x(k-1))
            x(k) = x(k-1) + eps(max(1,abs(x(k-1))));
        end
    end
    end
    
    function v = getfield_default(s, name, dflt)
    if isstruct(s) && isfield(s,name) && ~isempty(s.(name))
        v = s.(name);
    else
        v = dflt;
    end
    end
    