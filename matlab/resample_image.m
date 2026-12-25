function resample_image(inFile, outFile, pixelSize, bands)
%RESAMPLE_IMAGE Bring a GeoTIFF to another pixel size (cubic, UTM zone 35N).
%
%   resample_image("s2_10m.tif", "s2_1p25m.tif", 1.25)
%   resample_image("s1_10m.tif", "s1_1p25m.tif", 1.25, 1:2)   % keep VV and VH only

[image, ref] = readgeoraster(inFile, "OutputType", "double");
if nargin > 3
    image = image(:, :, bands);
end
scale = ref.CellExtentInWorldX / pixelSize;      % for example 10 / 1.25 = 8
[image, ref] = mapresize(image, ref, scale, "cubic");
geotiffwrite(outFile, image, ref, "CoordRefSysCode", 32635);
end
