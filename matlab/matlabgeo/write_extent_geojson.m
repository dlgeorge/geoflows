function write_extent_geojson(runid, x1,y1,x2,y2)
out = fullfile(runid, 'extent.geojson');

% Polygon ring (closed)
coords = [ ...
    x1 y1; ...
    x2 y1; ...
    x2 y2; ...
    x1 y2; ...
    x1 y1  ...
];

G = struct();
G.type = "FeatureCollection";
F = struct();
F.type = "Feature";
F.properties = struct('name','plot_extent');
F.geometry = struct('type','Polygon','coordinates',{{coords}});
G.features = F;

txt = jsonencode(G);
fid = fopen(out,'w'); fprintf(fid,'%s\n',txt); fclose(fid);
end
