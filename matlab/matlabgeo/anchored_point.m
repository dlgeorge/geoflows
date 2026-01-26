function [x, y] = anchored_point(anchor, x1, x2, y1, y2, xoff, yoff)
%ANCHORED_POINT Return an (x,y) point anchored to a domain corner.
%
% Usage:
%   [x,y] = anchored_point('upper_right', x1,x2,y1,y2, dx, dy)
%
% anchor options (case-insensitive):
%   'upper_right' (default)
%   'upper_left'
%   'lower_right'
%   'lower_left'
%
% xoff, yoff are offsets *in data units* inward from the anchor.

if nargin < 7
    error('anchored_point requires 7 arguments');
end

switch lower(anchor)
    case 'upper_left'
        x = x1 + xoff;
        y = y2 - yoff;

    case 'lower_right'
        x = x2 - xoff;
        y = y1 + yoff;

    case 'lower_left'
        x = x1 + xoff;
        y = y1 + yoff;

    otherwise
        % default: upper_right
        x = x2 - xoff;
        y = y2 - yoff;
end
end
