function write_figure_source_json(runid, meta)
out = fullfile(runid, 'figure_source.json');
txt = jsonencode(meta);
fid = fopen(out,'w'); fprintf(fid,'%s\n',txt); fclose(fid);
end
