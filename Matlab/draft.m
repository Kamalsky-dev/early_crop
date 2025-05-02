%% prints corner coordinates
% Define the polygon as a string in WKT format
polygonStr = 'POLYGON ((25.498366 45.731883, 25.556184 45.732628, 25.558036 45.660644, 25.500292 45.659901, 25.498366 45.731883))';

% Remove the 'POLYGON ((' prefix and '))' suffix
cleanStr = strrep(polygonStr, 'POLYGON ((', '');
cleanStr = strrep(cleanStr, '))', '');

% Split the string by comma to get each coordinate pair as a string
coordPairs = strsplit(cleanStr, ',');

% Initialize arrays for longitude and latitude
numPoints = length(coordPairs);
lon = zeros(1, numPoints);
lat = zeros(1, numPoints);

% Loop through each coordinate pair to extract values
for i = 1:numPoints
    % Remove any extra whitespace
    pairStr = strtrim(coordPairs{i});
    % Read the numbers; first is longitude and second is latitude
    values = sscanf(pairStr, '%f %f');
    lon(i) = values(1);
    lat(i) = values(2);
end

% Calculate geographic bounds
northLat = max(lat);
southLat = min(lat);
eastLong = max(lon);
westLong = min(lon);

% Display the results
fprintf('North Latitude: %f\n', northLat);
fprintf('West Longitude: %f\n', westLong);
fprintf('South Latitude: %f\n', southLat);
fprintf('East Longitude: %f\n', eastLong);
