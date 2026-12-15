-- Makes the Python cells of selected notebooks runnable in the browser.
--
-- Notebooks listed under `course: live-notebooks:` in _quarto.yml get each
-- code cell turned into a quarto-live (Pyodide) editor with a Run Code button.
-- Their saved outputs are dropped: students see the output of their own run.
-- Other notebooks are left as they are (static code + saved outputs).
--
-- Only list notebooks that run in plain browser Python: no local data files
-- and no packages such as shap, lime, ollama or nltk.

local function relpath()
  local input = quarto.doc.input_file or ""
  local root = quarto.project.directory
  if root and input:sub(1, #root) == root then
    return input:sub(#root + 2)
  end
  return input
end

local function is_listed(meta)
  local course = meta.course or {}
  local list = course["live-notebooks"]
  if not list then return false end
  -- Quarto rewrites these paths relative to the page ("../../1_DA1/x"),
  -- so strip leading "./" and "../" before comparing.
  local function norm(s) return (s:gsub("^[%./]+", "")) end
  local rel = norm(relpath())
  for _, item in ipairs(list) do
    if norm(pandoc.utils.stringify(item)) == rel then return true end
  end
  return false
end

local function convert_cell(div)
  if not div.classes:includes("cell") then return nil end
  local blocks = pandoc.List()
  for _, b in ipairs(div.content) do
    if b.t == "CodeBlock" and b.classes:includes("python") then
      if b.text:match("input%(") then
        blocks:insert(pandoc.RawBlock("html",
          '<p class="nb-hint"><i class="bi bi-info-circle"></i> This cell asks ' ..
          'for keyboard input with <code>input()</code>, which does not work ' ..
          'in the browser. Run it in Jupyter or Colab instead.</p>'))
      end
      b.classes = pandoc.List({ "pyodide" })
      blocks:insert(b)
    elseif b.t == "Div" and b.classes:find_if(function(c)
          return c:match("^cell%-output") end) then
      -- drop the saved output
    else
      blocks:insert(b)
    end
  end
  return blocks
end

function Pandoc(doc)
  if not (quarto.doc.input_file or ""):match("%.ipynb$") then return nil end
  if not is_listed(doc.meta) then return nil end
  return doc:walk({ Div = convert_cell })
end
