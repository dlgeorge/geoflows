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
        % Sequential: near-white -> blue
        anchors = [
            0.98 0.99 1.00
            0.70 0.82 0.95
            0.12 0.28 0.80
        ];
        cols = cmaps.ramps.piecewise_lerp(anchors, n);
    end

    function cols = diverging_brown_white_blue(n)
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

    
    % ---------------- helpers ----------------

    function cols = piecewise_lerp(anchors, n)
        if nargin < 2 || isempty(n), error('n required'); end
        if ~isscalar(n) || ~isfinite(n) || n < 2
            error('n must be a scalar >= 2');
        end
        n = double(n);

        K = size(anchors,1);
        if K < 2 || size(anchors,2) ~= 3
            error('anchors must be K-by-3 with K>=2');
        end

        t = linspace(0,1,n).';
        s = t*(K-1);
        i = floor(s) + 1;
        i(i >= K) = K-1;
        f = s - floor(s);

        c1 = anchors(i,:);
        c2 = anchors(i+1,:);
        cols = (1-f).*c1 + f.*c2;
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
