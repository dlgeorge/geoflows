function s = onoff(tf)
%ONOFF Convert logical to 'on'/'off' string.
%
% Usage:
%   s = onoff(true)   % -> 'on'
%   s = onoff(false)  % -> 'off'
%
% Accepts logicals or numeric 0/1.

if nargin < 1
    error('onoff requires one argument');
end

s = 'off';
if logical(tf)
    s = 'on';
end
end
