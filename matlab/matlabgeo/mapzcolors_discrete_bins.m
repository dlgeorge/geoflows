function zcolors = mapzcolors_discrete_bins(z, breaks, bin_rgb, varargin)
    %MAPZCOLORS_DISCRETE_BINS  Fast discrete mapper using discretize.
    %
    % breaks: interior edges (ascending), length n
    % bin_rgb: (n+1)-by-3
    
    p = inputParser;
    addParameter(p,'Closed','right',@(s)ischar(s)||isstring(s));
    parse(p,varargin{:});
    closed = lower(string(p.Results.Closed));
    
    breaks = breaks(:).';
    nbins  = numel(breaks) + 1;
    
    if size(bin_rgb,1) ~= nbins || size(bin_rgb,2) ~= 3
        error('mapzcolors_discrete_bins: bin_rgb must be %d-by-3.', nbins);
    end
    
    Z = z;
    nanmask = isnan(Z);
    
    edges = [-inf, breaks, inf];
    
    if closed == "right"
        idx = discretize(Z, edges, 'IncludedEdge','right');
    elseif closed == "left"
        idx = discretize(Z, edges, 'IncludedEdge','left');
    else
        error('Closed must be "right" or "left".');
    end
    
    % Build truecolor (no loops over breaks/channels)
    zcolors = nan([size(Z) 3]);
    m = ~nanmask;
    
    lin = idx(m);  % bin indices
    zcolors1 = zcolors(:,:,1); zcolors2 = zcolors(:,:,2); zcolors3 = zcolors(:,:,3);
    zcolors1(m) = bin_rgb(lin,1);
    zcolors2(m) = bin_rgb(lin,2);
    zcolors3(m) = bin_rgb(lin,3);
    zcolors(:,:,1) = zcolors1;
    zcolors(:,:,2) = zcolors2;
    zcolors(:,:,3) = zcolors3;
    end
    