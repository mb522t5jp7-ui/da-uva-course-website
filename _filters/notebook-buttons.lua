-- Adds "Download notebook" and "Open in Colab" buttons to the top of every
-- page that was rendered from a .ipynb file. Repo/branch come from the
-- `course:` block in _quarto.yml.

local function stringify(x)
  if x == nil then return nil end
  return pandoc.utils.stringify(x)
end

function Pandoc(doc)
  if not quarto.doc.is_format("html") then return doc end
  local input = quarto.doc.input_file
  if not input or not input:match("%.ipynb$") then return doc end

  local root = quarto.project.directory
  local rel = input
  if root and input:sub(1, #root) == root then
    rel = input:sub(#root + 2)
  end
  local filename = rel:match("([^/]+)$")

  local course = doc.meta.course or {}
  local repo = stringify(course.repo) or "OWNER/REPO"
  local branch = stringify(course.branch) or "main"
  local colab = "https://colab.research.google.com/github/" .. repo ..
                "/blob/" .. branch .. "/" .. rel

  -- The query string stops Quarto from rewriting "x.ipynb" to "x.html".
  filename = filename .. "?download"

  local html = string.format([[
<div class="nb-buttons">
  <a class="btn btn-sm btn-primary" href="%s" download>
    <i class="bi bi-download"></i> Download notebook</a>
  <a class="btn btn-sm btn-outline-secondary" href="%s" target="_blank" rel="noopener">
    <i class="bi bi-cloud"></i> Open in Colab</a>
  <span class="nb-hint">Working on your own computer? Use
    <a href="%ssetup.html#sync">course sync</a> to get every notebook at once.</span>
</div>]], filename, colab, string.rep("../", select(2, rel:gsub("/", ""))))

  table.insert(doc.blocks, 1, pandoc.RawBlock("html", html))
  return doc
end
