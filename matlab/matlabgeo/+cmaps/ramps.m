classdef ramps
%CMAPS.RAMPS  Central collection of RGB colormap ramps (static methods).
%
% Usage:
%   cols = cmaps.ramps.blue_white(n);
%   cols = cmaps.ramps.diverging_brown_white_blue(n);
%
% Returns:
%   cols: n-by-3 RGB in [0,1]

methods(Static)

    function cols = blue_white(n)
        % Strict monotone sequential: white -> dark blue
        if nargin < 1 || isempty(n)
            error('n is required');
        end
        if ~isscalar(n) || ~isfinite(n) || n < 2
            error('n must be a scalar >= 2');
        end
        n = double(n);

        c0 = [0.98 0.99 1.00];   % near-white
        c1 = [0.05 0.12 0.55];   % dark blue

        t = linspace(0,1,n).';
        cols = (1-t).*c0 + t.*c1;
        cols = min(max(cols,0),1);
    end

    function cols = earth_tan_brown(n)
        %CMAPS.RAMPS.EARTH_TAN_BROWN  Sequential light->dark earthy ramp.
        %
        % Designed for depth-type fields: white -> pale yellow -> tan -> brown -> dark reddish-brown.
        % Monotone-ish luminance so it stays readable in grayscale / for colorblind viewers.
        %
        % Usage:
        %   cols = cmaps.ramps.earth_tan_brown(n);

            if nargin < 1 || isempty(n)
                error('n is required');
            end
            if ~isscalar(n) || ~isfinite(n) || n < 2
                error('n must be a scalar >= 2');
            end
            n = double(n);

            % Anchors (light -> dark). Tweak if desired, but keep order for monotone luminance.
            anchors = [
                0.99 0.99 0.98   % near-white (slightly warm)
                0.99 0.96 0.72   % pale yellow
                0.93 0.84 0.58   % tan
                0.78 0.62 0.40   % brownish
                0.55 0.36 0.22   % deep brown
                0.38 0.18 0.12   % dark reddish-brown
            ];

            cols = cmaps.ramps.piecewise_lerp(anchors, n);

            % Safety clamp
            cols = min(max(cols,0),1);
        end

    function cols = white_to_red(n)
        %CMAPS.RAMPS.EARTH_WHITE_TO_REDBROWN  Strict monotone light->dark ramp.
        % White -> warm tan -> dark red-brown (via simple endpoint interpolation)
        %
        % Usage:
        %   cols = cmaps.ramps.earth_white_to_redbrown(n);

            if nargin < 1 || isempty(n)
                error('n is required');
            end
            if ~isscalar(n) || ~isfinite(n) || n < 2
                error('n must be a scalar >= 2');
            end
            n = double(n);

            c0 = [0.99 0.99 0.98];   % warm white
            c1 = [0.45 0.08 0.05];   % dark red-brown (top)

            t = linspace(0,1,n).';
            cols = (1-t).*c0 + t.*c1;
            cols = min(max(cols,0),1);
    end

    function cols = earth_white_redbrown(n)
    %CMAPS.RAMPS.EARTH_WHITE_YELLOW_TAN_BROWN_REDBROWN
    % Sequential earthy ramp for depth:
    %   warm white -> pale yellow -> tan -> brown -> dark red-brown
    % Designed to be monotone in brightness (good in grayscale) and avoid pink midtones.

        if nargin < 1 || isempty(n)
            error('n is required');
        end
        if ~isscalar(n) || ~isfinite(n) || n < 2
            error('n must be a scalar >= 2');
        end
        n = double(n);

        % Anchors chosen to avoid pink (keep G relatively high until late),
        % and to keep luminance decreasing.
        anchors = [
            0.99 0.99 0.98   % warm white
            0.99 0.95 0.70   % pale yellow
            0.90 0.78 0.50   % tan
            0.72 0.54 0.32   % brown
            0.55 0.28 0.14   % brown-red (still earthy, not magenta)
            0.25 0.08 0.03   % much darker brown
        ];

        cols = cmaps.ramps.piecewise_lerp(anchors, n);

        % Enforce monotone luminance (just in case numerical/anchor tweaks break it)
        cols = cmaps.ramps.enforce_monotone_luma(cols);
    end

    function cols = yellow_to_purple(n,anchors)
        %CMAPS.RAMPS.YELLOW_TO_PURPLE
        % Sequential ramp:
        %   white -> pale yellow -> orange -> red -> deep red -> purple
        %
        % Designed to:
        %   - Avoid pink midtones
        %   - Maintain approximately monotone luminance
        %   - Feel natural / earthy, not neon
        %
        % Usage:
        %   cols = earth_white_yellow_orange_red_purple(n)

            if nargin < 1 || isempty(n)
                error('n is required');
            end
            if ~isscalar(n) || ~isfinite(n) || n < 2
                error('n must be a scalar >= 2');
            end
            n = double(n);

            % Anchors carefully chosen:
            % - Keep G relatively high until orange stage (avoids pink)
            % - Only introduce purple once luminance is already low
            anchors = [
                0.99 0.99 0.98   % warm white
                0.99 0.95 0.65   % pale yellow
                0.96 0.70 0.30   % orange
                0.82 0.30 0.15   % red
                0.55 0.10 0.10   % deep red
                0.35 0.05 0.45   % dark red-purple
                0.20 0.05 0.40   % deep purple
            ];

            cols = cmaps.ramps.piecewise_lerp(anchors, n);

            % Optional: enforce monotone luminance if you use that helper
            if exist('cmaps.ramps.enforce_monotone_luma','file')
                cols = cmaps.ramps.enforce_monotone_luma(cols);
            end
        end

    function cols = diverging_blue_white_red(n, anchors)
        %CMAPS.RAMPS.DIVERGING_BLUE_WHITE_RED  n-by-3 RGB diverging ramp:
        % blue (neg) -> white (0) -> red (pos)
        %
        % Usage:
        %   cols = cmaps.ramps.diverging_blue_white_red(n);
        %   cols = cmaps.ramps.diverging_blue_white_red(n, anchors);
        %
        % Inputs:
        %   n       : number of colors (>= 3)
        %   anchors : optional 3x3 RGB anchors [blue; white; red]
        %
        % Output:
        %   cols : n-by-3 RGB in [0,1]
        %
        % Design:
        % - Always includes the center white exactly once.
        % - For odd n: symmetric counts on both sides.
        % - For even n: one more color on the positive side.

            if nargin < 1 || isempty(n)
                error('n is required');
            end
            if ~isscalar(n) || n < 3 || ~isfinite(n)
                error('n must be a scalar >= 3');
            end
            n = double(n);

            % default anchors
            if nargin < 2 || isempty(anchors)
                blue  = [0.10, 0.25, 0.80];
                white = [1.00, 1.00, 1.00];
                red   = [0.80, 0.15, 0.15];
            else
                if ~isnumeric(anchors) || ~isequal(size(anchors),[3 3])
                    error('anchors must be 3x3 RGB: [blue; white; red]');
                end
                blue  = anchors(1,:);
                white = anchors(2,:);
                red   = anchors(3,:);
            end

            % number of colors on each side of the center white
            n_neg = floor((n-1)/2);
            n_pos = (n-1) - n_neg;

            neg = cmaps.ramps.lerp_rows(blue,  white, n_neg + 1); % includes white at end
            pos = cmaps.ramps.lerp_rows(white, red,   n_pos + 1); % includes white at start

            cols = [neg(1:end-1,:); white; pos(2:end,:)];
            cols = cols(1:n,:); % safety
        end


    function cols = diverging_brown_white_blue_v0(n)
        % Diverging: brown -> white -> blue, with single center white
        brown = [0.42, 0.24, 0.10];
        white = [1.00, 1.00, 1.00];
        blue  = [0.10, 0.25, 0.80];
        cols = cmaps.ramps.diverging3(brown, white, blue, n);
    end

    function cols = diverging_brown_white_blue(n, anchors)
        %CMAPS.RAMPS.DIVERGING_BROWN_WHITE_BLUE  n-by-3 RGB diverging ramp:
        % brown (neg) -> white (0) -> blue (pos)
        %
        % Usage:
        %   cols = cmaps.ramps.diverging_brown_white_blue(n);
        %   cols = cmaps.ramps.diverging_brown_white_blue(n, anchors);
        %
        % Inputs:
        %   n       : number of colors (>= 3)
        %   anchors : optional 3x3 RGB anchors [brown; white; blue]
        %
        % Output:
        %   cols : n-by-3 RGB in [0,1]
        %
        % Design:
        % - Always includes the center white exactly once.
        % - For odd n: symmetric counts on both sides.
        % - For even n: one more color on the positive side.

            if nargin < 1 || isempty(n)
                error('n is required');
            end
            if ~isscalar(n) || n < 3 || ~isfinite(n)
                error('n must be a scalar >= 3');
            end
            n = double(n);

            % default anchors
            if nargin < 2 || isempty(anchors)
                brown = [0.42, 0.24, 0.10];
                white = [1.00, 1.00, 1.00];
                blue  = [0.10, 0.25, 0.80];
            else
                if ~isnumeric(anchors) || ~isequal(size(anchors),[3 3])
                    error('anchors must be 3x3 RGB: [brown; white; blue]');
                end
                brown = anchors(1,:);
                white = anchors(2,:);
                blue  = anchors(3,:);
            end

            % number of colors on each side of the center white
            n_neg = floor((n-1)/2);
            n_pos = (n-1) - n_neg;

            neg = cmaps.ramps.lerp_rows(brown, white, n_neg + 1);  % includes white at end
            pos = cmaps.ramps.lerp_rows(white, blue,  n_pos + 1);  % includes white at start

            cols = [neg(1:end-1,:); white; pos(2:end,:)];
            cols = cols(1:n,:);  % safety
        end

     function cols = water_to_mud(n)
        %CMAPS.RAMPS.WATER_TO_MUD  Realistic sequential ramp for "water -> muddy water -> mud".
        % Intended for sv where:
        %   sv = 0   => clear water
        %   sv ~0.6+ => muddy / high sediment concentration
        %
        % Usage:
        %   cols = cmaps.ramps.water_to_mud(n);

        if nargin < 1 || isempty(n)
            error('n is required');
        end
        if ~isscalar(n) || ~isfinite(n) || n < 2
            error('n must be a scalar >= 2');
        end
        n = double(n);

        % Anchors: blue -> teal -> murky green-brown -> brown -> dark brown
        anchors = [
            0.10 0.30 0.80   % water blue
            0.12 0.52 0.70   % teal / shallow water
            0.30 0.62 0.52   % green-gray (murky transition)
            0.55 0.54 0.32   % muddy water (greenish-brown)
            0.55 0.36 0.20   % brown
            0.30 0.18 0.10   % dark brown (max)
        ];

        cols = cmaps.ramps.piecewise_lerp(anchors, n);

        % Optional: keep within [0,1]
        cols = min(max(cols,0),1);
    end
   
    
    % ---------------- helpers ----------------

    function cols = enforce_monotone_luma(cols)
    % Ensure perceived brightness never increases down the ramp.
        w = [0.2126; 0.7152; 0.0722];
        Y = cols*w;

        for k = 2:size(cols,1)
            if Y(k) > Y(k-1)
                target = max(0, Y(k-1) - 1e-6);
                if Y(k) > 0
                    cols(k,:) = cols(k,:) * (target / Y(k));
                    cols(k,:) = min(max(cols(k,:),0),1);
                    Y(k) = cols(k,:)*w;
                end
            end
        end
    end

    function cols = piecewise_lerp(anchors, n)
    % Interpolate through K anchors to produce n colors (includes BOTH endpoints).
    %
    % anchors: K-by-3
    % cols   : n-by-3

        if nargin < 2 || isempty(n), error('n required'); end
        if ~isscalar(n) || ~isfinite(n) || n < 2
            error('n must be scalar >= 2');
        end
        n = double(n);

        if ~isnumeric(anchors) || size(anchors,2) ~= 3 || size(anchors,1) < 2
            error('anchors must be K-by-3 with K>=2');
        end

        K = size(anchors,1);
        x  = linspace(0,1,K);
        xq = linspace(0,1,n);

        cols = interp1(x, anchors, xq, 'linear');   % endpoints included exactly
        cols = min(max(cols,0),1);
    end



    function cols = diverging3(cneg, c0, cpos, n)
        if ~isscalar(n) || ~isfinite(n) || n < 3
            error('n must be a scalar >= 3');
        end
        n = double(n);

        n_neg = floor((n-1)/2);
        n_pos = (n-1) - n_neg;

        neg = cmaps.ramps.piecewise_lerp([cneg; c0], n_neg + 1); % includes c0
        pos = cmaps.ramps.piecewise_lerp([c0; cpos], n_pos + 1); % includes c0

        cols = [neg(1:end-1,:); c0; pos(2:end,:)];
        cols = cols(1:n,:); % safety
    end

    function A = lerp_rows(c1, c2, m)
    % m-by-3 including both endpoints when m>=2
        if m <= 0
            A = zeros(0,3);
            return
        end
        if m == 1
            A = c1;
            return
        end
        t = linspace(0,1,m).';
        A = (1-t).*c1 + t.*c2;
    end

end
end
