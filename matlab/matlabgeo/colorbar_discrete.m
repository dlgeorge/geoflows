function hcbar = colorbar_discrete(flow_colormap, axhandle)
%COLORBAR_DISCRETE Discrete colorbar for an N×4 [break, r, g, b] table.
%
% Convention used here (matches your label logic):
%   - N colors (rows)
%   - N-1 breakpoints are taken from flow_colormap(1:N-1,1)
%   - Bin labels:
%       < b1
%       b1 to b2
%       ...
%       > b_{N-1}
%
% The last row's first-column value is ignored (can be repeated).

    if nargin < 2 || isempty(axhandle)
        axhandle = gca;
    end

    if isempty(flow_colormap) || size(flow_colormap,2) < 4
        error('colorbar_discrete: flow_colormap must be N×4 (or more).');
    end

    ncolors = size(flow_colormap,1);

    % Apply colormap
    colormap(axhandle, flow_colormap(:,2:4));

    % Breakpoints (N-1 of them)
    if ncolors < 2
        breaks = flow_colormap(1,1);
    else
        breaks = flow_colormap(1:ncolors-1,1);
    end

    % Colorbar ticks centered in each color band
    ticks = linspace(0,1,ncolors+1);
    cticks = ticks(1:end-1) + 0.5*(ticks(2)-ticks(1));

    % Labels
    celllabels = cell(ncolors,1);
    celllabels{1} = ['< ', num2str(breaks(1))];

    for j = 2:ncolors-1
        celllabels{j} = [num2str(breaks(j-1)),' to ', num2str(breaks(j))];
    end

    if ncolors == 1
        celllabels{1} = num2str(breaks(1));
    else
        celllabels{ncolors} = ['> ', num2str(breaks(end))];
    end

    hcbar = colorbar('peer', axhandle, 'Ticks', cticks, 'TickLabels', celllabels);
end
